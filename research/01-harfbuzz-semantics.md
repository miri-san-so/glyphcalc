# 01 — HarfBuzz GSUB semantics: verified behaviour, limits, and performance

Research track: check every engine-semantics assumption in `00-baseline-design.md` against
HarfBuzz source code and against tiny test fonts, and measure the limits.

Evidence labels used throughout:
- **VERIFIED**: tested with a font built for this report. Results come from both `hb-shape` 14.2.1 (Homebrew)
  and uharfbuzz 0.57.0, which bundles HarfBuzz 15.0.0. The two always agreed.
- **SOURCED**: read in the HarfBuzz source. Line numbers refer to tag **14.2.1** unless another tag is named.
- **INFERRED**: reasoned from the source or the spec but not tested directly.

---

## 0. Decision-relevant summary (read this first)

| # | Finding | Status | Impact on baseline |
|---|---------|--------|--------------------|
| A | **Addition needs a constant number of passes, not N+1.** Digit a_i and its partner b_i are always exactly `|B|+1` glyphs apart. A fixed-length lookahead (`ANY × m`, then `B_y`) pairs every column in ONE forward pass. A working prototype uses 3 top-level lookups (TAG Type 8, PAIR Type 6, CARRY Type 8) plus 10 nested setters. It adds random numbers of up to **100 digits** with **0 mismatches in 2000 cases** (repeated at 30, 64 and 100 digits). | VERIFIED | **Replaces the "TRANSPORT × K passes" stage.** That stage was the costliest part of the baseline. |
| B | Type 8 is a right-to-left transducer: its lookahead sees output already substituted in this pass, and its backtrack sees unprocessed input. Tested with a 100,000-glyph ripple. | VERIFIED | Confirms baseline |
| C | A forward Type 6 lookup is a left-to-right transducer: its backtrack reads the output buffer, and its lookahead reads raw input. Tested with a 100,000-glyph ripple. | VERIFIED | Confirms baseline |
| D | **The whole GSUB is silently dropped** if the total number of lookup subtables, summed over every LookupList entry, is ≥ **16384** (`HB_SANITIZE_MAX_SUBTABLES`). 16383 works; 16384 gives no substitution at all, including Type 8. | VERIFIED | Hard budget. feaLib Format-3 output (one subtable per rule) eats it quickly. |
| E | **The whole GSUB is also silently dropped** if the sanitizer's byte budget runs out. The budget is 64 × the GSUB size, and an aliased Lookup body counts once for every LookupList entry that points to it. A 2 KB body aliased 65× works; aliased 129× drops the GSUB. fontTools' removal of duplicate *rule records* triggers the same failure: 1000 distinct 300-rule passes compiled to 13.9 KB and were rejected. | VERIFIED | Limits "repeat the same pass many times by aliasing". Generators must check walked bytes ≤ 64 × real bytes. |
| F | HarfBuzz **sorts the lookups in each stage by LookupList index and removes duplicates**. The order in the feature does not matter, and listing a lookup twice runs it once. Distinct indices whose LookupList entries point at the *same* Lookup table **do** each run. fontTools creates that aliasing automatically when two lookups compile to identical bytes. | VERIFIED + SOURCED | Lookup order = index order. Repeated passes need distinct indices but can share one body. |
| G | The shaping budget `max_ops` is `max(4096·len, 65536)` in 12.0–15.1 and `max(65536·len, 524288)` in 15.2+. `len` is the input length *before* any insertion. Each nested-lookup call costs 1, plus the span of the matched context. A pass that fires on every glyph costs about 2 ops per glyph, so about **2,050 such passes** fit for long strings. | VERIFIED | Not binding for the constant-pass design. It would bind a design with thousands of passes. |
| H | **Failure modes are silent and partial.** From 12.0 on, running out of `max_ops`, hitting the nesting limit, or exceeding `max_len` sets `buffer->successful = false`. Every later *forward* lookup then does nothing, but **Type 8 lookups still run**. Changes already made in place survive. `hb_shape()` returns the partial buffer, and `hb_shape_full()` returns false. In 11.x and earlier, an exhausted nested call is skipped and shaping continues. | VERIFIED + SOURCED | Wrong answers rather than visible errors. Design for headroom. |
| I | You **cannot** have 65535 useful lookups. LookupList offsets are Offset16, which allows about 6,500 distinct single-subtable lookups with an ideal packer. fontTools' packer fails at about **3,346** distinct Extension lookups. Aliased lookups cost only 2 bytes per entry (16,383 checked). | VERIFIED | Upper bound on distinct passes |
| J | IgnoreMarks, UseMarkFilteringSet and MarkAttachmentType all make context matching skip **any number** of glyphs (50,000 tested). Changing a glyph's GDEF class takes effect immediately, even later in the same pass. GDEF marks get zero advance (plus a fallback offset) when the font has no GPOS. | VERIFIED | A cheap "nearest visible glyph" context. Hidden state glyphs can be marks. |
| K | A chain lookup can call itself recursively. That emulates a loop of up to 64 iterations inside ONE lookup. Iteration 65 aborts the rest of forward shaping (finding H). Type 8 can never be nested. | VERIFIED + SOURCED | A curiosity. The 64 limit and the fatal failure make it a poor building block. |
| L | The input sequence is limited to 64 glyphs (`HB_MAX_CONTEXT_LENGTH`). **Backtrack and lookahead have no length limit** (200 tested). | VERIFIED | Makes the fixed-distance pairing in A possible for N ≫ 64 |
| M | Type 2 multiple substitution inserts K = 21 / 101 / 1001 / 5000 / 20000 glyphs, both standalone and contextually. Every inserted glyph gets the cluster value of the source glyph. If the buffer grows past `max_len` (≈ max(256·len, 65536)), that lookup's whole output is discarded and shaping fails (finding H). | VERIFIED | Confirms baseline step 3 |
| N | feaLib traps: (1) it removes a repeated `lookup X;` from a feature; (2) inline substitutions turn into hidden extra lookups: a 300-rule pass compiled to **11 lookups** because conflicting inline mappings cannot be merged; (3) it is slow (about 64 s per 1000 lookups of 300 rules), and 6000 lookups pushed it into a fontTools overflow resolution that ran for more than 10 minutes. | VERIFIED | Generate GSUB programmatically (otTables), with explicit shared nested lookups |
| O | Speed: about **0.12–0.18 µs per glyph per pass** (HB 15.0; HB 14.2.1 is 1.1–1.5× slower). 1000 passes × 30 glyphs takes 5.3 ms per shape, and 1000 passes × 3000 glyphs takes 0.5 s. A pipeline that matches nothing costs about 8 µs flat. The constant-pass adder needs 3.6 µs for `777+888=` and 0.1 ms for 30+30 digits. | VERIFIED | Speed rules out designs with thousands of passes for long text. The constant-pass design is cheap. |

**What BREAKS in the baseline:**
1. The estimate of "K = N+1 transport passes" is wrong in a good way: addition needs O(1) passes (A).
2. The "~300 rules per pass × N passes" budget has to be re-checked against the 16384-subtable cap (D) and against feaLib's hidden lookup explosion (N).

No baseline assumption about Type 8 or Type 6 direction is broken.

---

## 1. Environment and method

- `hb-shape` / `hb-view` **14.2.1** (Homebrew).
- uharfbuzz 0.57.0, which bundles **HarfBuzz 15.0.0**. It has the same limits as 14.2.1.
- fontTools 4.53.1 and Python 3.12.
- HarfBuzz source: a shallow clone of `main` (meson version 15.2.0, commit `8b91135`, 2026-12-21), with tags 2.6.4 … 15.2.0 fetched for history. The 14.2.1 tag is checked out as a worktree.
- Scratch directory with every script and font: `/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/`
  - `hbtest.py`: helper library. It builds fonts with feaLib (`build_font`) or straight from otTables with every lookup wrapped as an Extension (`build_font_programmatic`), and shapes text with the CLI or with uharfbuzz.
  - `t1_t2_ripple.py`, `t3_ignore_order.py`, `t4_classes_multiple.py`, `t5_dedupe_order.py`, `t5c_sharing.py`,
    `t5d_shared_offsets.py`, `t6_max_ops.py`, `t6b_sanitize_limits.py`, `t8_flags_recursion.py`, `t8e_recursion.py`,
    `t9_constant_pass_addition.py`, `t10_misc.py`, `bench_perf.py`.
- Every test font uses `languagesystem DFLT dflt;` and puts its lookups in `rlig`. Text is shaped with `guess_segment_properties`: digits are Common script, and the engine falls back to DFLT.

Run any test with `python3.12 <script>` from the scratch directory. hb-shape is called as
`hb-shape FONT --no-positions --output-format=json --text=TEXT`.

---

## 2. Q1 — Type 8 (reverse chaining single substitution)

**Source (SOURCED).** In `hb-ot-layout.cc:1951-1968`, `apply_backward()` walks `buffer->idx` from `len-1` down to 0 and works **in place** (`assert (!buffer->have_output)`, `hb-ot-layout.cc:2001`). `ReverseChainSingleSubstFormat1::apply` calls `match_backtrack`, which reads `out_info`. With no output buffer that is the same array as `info`, so the glyphs to the left are still raw. `match_lookahead` reads `info[idx+1..]`, and those glyphs have already been rewritten by this pass. Then it calls `replace_glyph_inplace`.

Two more rules:
- `ReverseChainSingleSubstFormat1.hh:117`: `if (c->nesting_level_left != HB_MAX_NESTING_LEVEL) return false;`. **Type 8 cannot be called from a chain rule.**
- `apply_backward` **does not check** `buffer->successful` (finding H).

**Tests (VERIFIED, `t1_t2_ripple.py`):**

```fea
# t1a: lookahead sees glyphs substituted earlier in the same pass
feature rlig { rsub a' [x p] by x; } rlig;        # "a"*200 + "p"  ->  x*200 p     (all 200 rewritten)
# t1b: backtrack sees UNsubstituted input
feature rlig { rsub [p x] a' by x; } rlig;        # "paaaaa"       ->  p x a a a a (only the first a)
# t1c: a real 200-digit carry ripple in ONE lookup
@CARRY_IN = [d0c inc];
lookup INCREMENT {
  rsub d9' @CARRY_IN by d0c;
  rsub [d0 d1 d2 d3 d4 d5 d6 d7 d8]' @CARRY_IN by [d1 d2 d3 d4 d5 d6 d7 d8 d9];
} INCREMENT;                                       # "1" + "9"*199 + "+"  ->  d2 d0c*199 inc
```

The same INCREMENT font on `"1" + "9"*99999 + "+"` (100,001 glyphs) gives `d2 d0c*99999 inc`, correct, in 4.1 ms per shape (uharfbuzz).
**Conclusion:** one Type 8 lookup propagates state across a run of any length. Type 8 never touches `max_ops` through recursion. It only pays a small unsafe-to-break flag cost per match.

## 3. Q2 — Forward Type 6 chain context

**Source (SOURCED).** In `hb-ot-layout.cc:1917-1945`, `apply_forward()` uses the in/out buffer: `clear_output()`, then `sync()`. `skipping_iterator_t::prev()` (`hb-ot-layout-gsubgpos.hh:614-621`) matches backtrack against `c->buffer->out_info`, which holds this lookup's output so far. `backtrack_len()` is `have_output ? out_len : idx` (`hb-buffer.hh:236`). Lookahead uses `next()` on `info[idx+1..]`, the input not yet processed.

**Tests (VERIFIED):**

```fea
feature rlig { sub [p x] a' by x; } rlig;   # "p"+"a"*200    -> p x*200   (backtrack sees output; 100,000-long also OK, 6.9 ms)
feature rlig { sub a' [x p] by x; } rlig;   # "aaaaap"       -> a a a a x p  (lookahead sees raw input)
```

**Conclusion:** a forward chain lookup is a left-to-right transducer whose state is the glyph identity of the previous output.

## 4. Q3 — `ignore sub` (zero nested lookups), rule order, subtable order

**Source (SOURCED).** In `hb_ot_layout_lookup_accelerator_t::apply` (`hb-ot-layout-gsubgpos.hh` around line 4575), the subtables are tried in order with `hb_any`, which short-circuits. **The first subtable that returns true wins.** A rule that matches but has 0 lookup records still returns true, and `apply_lookup` then moves the cursor to the end of the matched input.

**Tests (VERIFIED, `t3_ignore_order.py`):**

| Lookup | Input → output | Shows |
|---|---|---|
| `ignore sub q a'; sub a' by x;` (feaLib: 1 subtable, Format 1) | `qaa` → `q a x`; `aqa` → `x q a` | The ignore rule consumes the position |
| `ignore sub a' a; sub a' by x;` (2 subtables, Format 3) | `aaa` → `a a x` | Same, across subtables |
| `ignore sub a' b'; sub b' by y; sub a' by x;` (Type 5) | `abab` → `a b a b`; `bb` → `y y` | A 2-glyph ignore input consumes **both** glyphs (the `b` is skipped) |
| `sub a' b by x; sub a' by y;` (1 subtable) | `ab` → `x b` | Rule order inside a subtable: first match wins |
| `sub a' by y; sub a' b by x;` | `ab` → `y b` | Same, reversed |
| `sub a' by x; subtable; sub a' by y;` | `aa` → `x x` | First subtable wins |
| `sub a' b by x; subtable; sub a' by y;` | `ab` → `x b`, `aa` → `y y` | A failing subtable falls through to the next |
| `ignore sub a' b; subtable; sub a' by y;` | `ab` → `a b`, `aa` → `y y` | An ignore in subtable 1 blocks subtable 2 |

feaLib detail: it emits Type 5 (`ContextSubst`) when there is no backtrack or lookahead, and Type 6 otherwise. It picks Format 1, 2 or 3 per lookup. Inline `by` substitutions become anonymous Type 1 lookups appended to the LookupList (see N).

## 5. Q4 — Class→class inline substitution; Type 2 multiple substitution

**VERIFIED (`t4_classes_multiple.py`):**

```fea
@DIG = [d0 d1 d2 d3 d4 d5 d6 d7 d8 d9];  @TAG = [t0 t1 t2 t3 t4 t5 t6 t7 t8 t9];
feature rlig { sub p @DIG' by @TAG; sub @TAG @DIG' by @TAG; } rlig;
# "p0123456789 5" -> p t0 t1 t2 t3 t4 t5 t6 t7 t8 t9 space d5   (class->class, plus backtrack-on-output ripple)

feature rlig { sub eq by eq slot slot ... ; } rlig;          # standalone, K slots
feature rlig { sub @DIG eq' by eq slot slot ... ; } rlig;    # contextual (feaLib emits chain + Type 2)
```

| K | `12=` standalone | `12=` contextual | `=` contextual | `1=2=` | cluster of inserted slots |
|---|---|---|---|---|---|
| 21 | `d1 d2 eq slot*21` | same | `eq` (no digit before it, so no match) | both `=` expanded | 2 (the `=` cluster); `1=2=` → {1, 3} |
| 101 | ✓ | ✓ | ✓ | ✓ | same |
| 1001 | ✓ | ✓ | ✓ | ✓ | same |
| 5000 | ✓ | ✓ | ✓ | ✓ | same |
| 20000 | ✓ | ✓ | ✓ | 40,004 glyphs ✓ | same |

`max_len` overflow (VERIFIED, `t10_misc.py`): with `sub eq by eq slot*40000`, `a=a=` grows to 80,004 glyphs and works, because the check is on allocation. `a=a=a=` (6 chars, about 120K glyphs needed) returns `a eq a eq a eq`: **the whole Type 2 lookup's output is discarded**, and `hb_shape_full` returns false. Deletion works: `sub m by NULL;` turns `amamb` into `a a b`.

## 6. Q5 — Duplicate lookup indices, order, and sharing

**Source (SOURCED).** `hb-ot-map.cc:362-377`: "Sort lookups and merge duplicates". For each stage, the lookups of all features in that stage are `qsort`ed by **LookupList index** and duplicates are merged. In the default shaper, `ccmp locl rlig calt clig liga rclt …` all fall into the same GSUB stage. The pauses come only after `rvrn` and the direction features (`hb-ot-shape.cc:329-376`).

**VERIFIED (`t5_dedupe_order.py`).** Lookup STEP maps a→b, b→c, c→d.

| Feature content | `a` → |
|---|---|
| `[0]` | b |
| `[0, 0]` (raw, bypassing feaLib) | **b**: deduplicated |
| `[0, 0, 0]` | b |
| STEP listed in both `rlig` and `calt` | b |
| two identical copies at indices 0 and 1 | **c**: both run |
| feature `[TO_B(idx1), TO_C(idx0)]` | **b**: TO_C (b→c) ran first because its index is lower |
| `ccmp=[TO_B idx1]`, `calt=[TO_C idx0]` | b: features merge into one index-sorted list |

feaLib also drops `lookup STEP; lookup STEP;` down to `[0]` when it compiles.

**Sharing (VERIFIED, `t5c_sharing.py`, `t5d_shared_offsets.py`):** fontTools' writer removes duplicates of *any* subtable whose bytes are identical, **Lookup tables included**. 1000 identical 300-rule passes that call 30 shared setter lookups compiled into 1030 LookupList entries but only **31 unique Lookup/subtable offsets**. The GSUB was 11,268 bytes, so each extra pass cost 4 bytes: 2 in the LookupList and 2 in the Feature. HarfBuzz runs each aliased entry as a separate pass (6000 aliased passes ran correctly in `t6_max_ops.py`). Limits on this: E and D.

## 7. Q6 — Limits and what happens when they are exceeded

### 7.1 Constants across versions (SOURCED, `src/hb-limits.hh`; older versions keep them in `hb-buffer.hh` and `hb-ot-layout-common.hh`)

| Version (date) | MAX_LEN factor / min | MAX_OPS factor / min | NESTING | CONTEXT (input) | SANITIZE ops factor / max subtables |
|---|---|---|---|---|---|
| 2.6.4 (2019-10) | 32 / 8192 | 64 / 1024 | **6** | 64 | 8 / – |
| 3.4.0 – 11.x (2022–2025) | 64 / 16384 | 1024 / 16384 | 64 | 64 | 64 / 16384 |
| 12.0.0 – 15.1.0 (2025-09 → 2026-11), incl. **14.2.1** | 256 / 65536 | **4096 / 65536** | 64 | 64 | 64 / 16384 |
| 15.2.0 (2026-11-19) and main | 512 / 65536 | **65536 / 524288** | 64 | 64 | 64 / 16384 |

`max_len = max(len·FACTOR, MIN)` and `max_ops = max(len·FACTOR, MIN)` are computed in `hb_buffer_t::enter()` (`hb-buffer.cc:326-339`). **`len` is the number of input characters.** Glyphs inserted later do not raise the budget.

### 7.2 Where `max_ops` is charged in 14.2.1 (SOURCED)
- `hb_ot_apply_context_t::recurse()` (`hb-ot-layout-gsubgpos.hh:692-712`): **1 per nested lookup call.** At nesting level 0 it sets `buffer->successful = false`.
- `_infos_set_glyph_flags` (`hb-buffer.hh:650-664`): `end - start` per unsafe-to-break flagging. Every successful context match flags its whole span (backtrack + input + lookahead). Spans over 255 are skipped (`hb-buffer.hh:499`).
- `shift_forward` (`hb-buffer.cc:224-234`), `merge_clusters` / `merge_out_clusters` (`hb-buffer.cc:546-583`), `set_masks` (`hb-buffer.cc:528`).
- **Not charged in ≤15.1:** walking the buffer, skipping glyphs, failed match attempts, plain Type 1/2/4 substitution outside a chain. A pipeline of 6000 plain Type 1 passes costs nothing.
- **15.2.0+ adds charges**: `len/16` per lookup pass (`hb-ot-layout.cc:2075`), `skipped/32` in the skipping iterator (`charge_skipped`), per-rule/per-subtable charges in `would_apply` and `SubstLookup.hh:104`. It also raises the budget 16×.
- **11.x and earlier:** only `recurse()` charges, and running out just makes that nested call return false. Shaping carries on.

### 7.3 Measured exhaustion (VERIFIED, `t6_max_ops.py 6000 chain`)

The test chains 6000 identical passes `sub [c0..c5999]' lookup INC;` (INC: c_k → c_{k+1}). Every glyph fires in every pass, and the last glyph is a sentinel `e` that a final Type 8 lookup turns into `f`.

| Input length L (incl. sentinel) | Budget max(4096·L, 65536) | Passes completed | Output |
|---|---|---|---|
| 2 | 65,536 | 6000 (all) | `c6000 f` |
| 5 | 65,536 | 6000 (all) | `c6000*4 f` |
| 9 | 65,536 | **4096** = 65536 / (2·8) | `c4096*8 f`, hb_shape_full FALSE |
| 17 | 69,632 | **2176** = 69632 / (2·16) | `c2176*16 f` |
| 33 | 135,168 | 2112 | `c2112*32 f` |
| 101 | 413,696 | 2068.5 | `c2069*48 c2068*52 f`: **half a pass persisted** |
| 1001 | 4,100,096 | 2050.05 | `c2051*48 c2050*952 f` |

The cost is exactly **2 ops per firing glyph per pass**: 1 recurse plus a span of 1. The sentinel was always turned into `f`, which shows that **Type 8 lookups after the failure still run.** The same 6000 passes as plain Type 1 lookups (no chain) cost 0 ops. The only reason that variant failed was the sanitizer (7.4).

**Nesting-limit failure (VERIFIED, `t8e_recursion.py`):** see §9.3. A string that needs depth 65 or more stops every later forward lookup but not Type 8. Partial in-place changes stay.

**Why partial results stay (SOURCED):** `hb_buffer_t::sync()` (`hb-buffer.cc:416-441`) skips the out→in swap when `!successful`. Single substitutions are written in place (`out_info == info`), so they survive. Insertions have already switched to a separate out-buffer, so they are discarded (as in §5). `apply_forward` loops `while (buffer->successful)`, so every later forward lookup is a no-op. `apply_backward` has no such check. `hb_shape()` (`hb-shape.cc:189-195`) ignores the return value of `hb_shape_full()`, so applications get the partial buffer with no error.

### 7.4 Sanitizer limits that drop the entire GSUB (VERIFIED, `t6b_sanitize_limits.py`)

`Lookup::sanitize` calls `c->visit_subtables(count)` (`hb-ot-layout-common.hh:1388`). That fails once the running total reaches `HB_SANITIZE_MAX_SUBTABLES = 0x4000` (`hb-sanitize.hh:120, 148-152`). It is counted **per LookupList entry**, so aliases count again. `check_range` charges the bytes checked against `max_ops = max(64·table_bytes, 16384)` (`hb-sanitize.hh:110-117, 275-280`). After 32 neutering edits the table is rejected entirely.

| Configuration | Result for `a` (expected `b`) |
|---|---|
| 1023 lookups × 16 subtables = 16,368 | `b` ✓ |
| 1024 × 16 = **16,384** | `a`: **GSUB ignored** |
| 16,383 aliased lookups × 1 subtable | `b` ✓ |
| 16,384 × 1 | `a`: **GSUB ignored** |
| 2 KB single-subst body aliased 65× | `b` ✓ |
| same body aliased 129× | `a`: **GSUB ignored** (byte budget) |
| 20-byte body aliased 12,001× | `b` ✓ |

The same 6000 passes from §7.3, compiled as aliased plain Type 1 lookups with a 6000-entry mapping, produced **no substitution at all**. Even the Type 8 sentinel did not run, because of the byte budget. Silent failure, no warning from any tool.

### 7.5 Lookup and subtable counts in practice
- `LookupCount` and `SubTableCount` are uint16, so the format allows 65535. In practice:
  - **≤ 16,383 subtables summed over all LookupList entries** (D).
  - LookupList → Lookup offsets are **Offset16**. Each distinct Lookup needs about 8 bytes (header plus one offset) and 2 in the list, so an ideal packer stops at about 6,550 distinct lookups. **fontTools stops at about 3,346** distinct Extension lookups: it interleaves the 8-byte Extension records, and both `hb.repack` and its own resolver fail (`OTLOffsetOverflowError` at lookup 3346). Aliased entries cost 2 bytes each.
  - Subtable *bodies* can be megabytes if every lookup is an Extension lookup (Offset32).
- `HB_MAX_LOOKUP_VISIT_COUNT` (35000) and `HB_MAX_DEPEND_RECURSE_PATHS` apply only to closure and subsetting, not to shaping.

## 8. Q7 — Performance

The synthetic benchmark (`bench_perf.py`):
- 30 state glyphs.
- 30 shared setter lookups.
- Each pass is ONE ChainContextSubst subtable (Format 1) with 300 rules, `sub s_L s_C' lookup SET_((L+C+v)%30)` for L in 0..9 and C in 0..29. It fires on about 1/3 of the glyphs.
- There are V distinct pass bodies, aliased round-robin, to stay within E and I.
- Every result is checked against a Python reference simulation.
- The "pad" variants add one unreachable, unique rule to every rule set (explained below).

Times are mean µs per `hb_shape` call:
- HB15 is uharfbuzz with HarfBuzz 15.0.0.
- HB14 is `hb-shape --num-iterations` with HarfBuzz 14.2.1.

The machine is an Apple-silicon Mac. The fonts are in `fonts/perf/`.

| Font | Passes P | Distinct bodies V | Font bytes | GSUB bytes | Build s | len 30 HB15 / HB14 | len 300 HB15 / HB14 | len 3000 HB15 / HB14 | Output |
|---|---|---|---|---|---|---|---|---|---|
| base (no passes) | 0 | – | 4,276 | 2,574 | 0.01 | 1.0 / 0.7 µs | 5.5 / 5.4 µs | 50 / 53 µs | ✓ |
| main | 50 | 50 | 11,796 | 10,094 | 0.23 | 186 / 248 µs | 1.86 / 2.51 ms | 18.5 / 25.5 ms | ✓ exact |
| main | 200 | 100 | 12,396 | 10,694 | 1.3 | 0.93 / 1.33 ms | 8.85 / 12.6 ms | 79 / 121 ms | ✓ exact |
| main | 1000 | 100 | 15,596 | 13,894 | 13.2 | (1.7 µs) | (7 µs) | (79 µs) | **✗ GSUB dropped** (0 passes applied) |
| main, all distinct | 1000 | 1000 | 15,596 | 13,894 | 8.9 | (2.4 µs) | (9 µs) | (83 µs) | **✗ GSUB dropped** |
| pad | 200 | 100 | 147,684 | 145,984 | 2.0 | 1.47 / 2.20 ms | 13.1 / 14.3 ms | 107 / 143 ms | ✓ exact |
| pad | 1000 | 100 | 150,884 | 149,184 | 10.3 | 5.32 / 7.89 ms | 55.1 / 76.5 ms | 516 / 723 ms | ✓ exact |
| pad, all distinct | 1000 | 1000 | 1,417,624 | 1,415,924 | 8.2 | 4.64 / 5.88 ms | 43.6 / 59.6 ms | 431 / 599 ms | ✓ exact |
| pad | 5000 | 100 | 166,884 | 165,184 | 41.7 | (45 µs) | (50 µs) | (98 µs) | **✗ GSUB dropped** |

What the table shows:
- **Cost scales linearly with passes × glyphs: about 0.12–0.18 µs per glyph per pass** on HB 15.0. HB 14.2.1 is 1.1–1.5× slower. Rule count barely matters, because Format 1 rule sets are indexed by the current glyph.
- **The sanitizer drops the GSUB even without lookup aliasing.** fontTools also removes duplicate *rule records and rule sets* (`ChainSubRule`, coverages). The 1000 "distinct" bodies differ only in their nested lookup indices, so they share almost every rule and compile to just 13.9 KB. The sanitizer, though, walks every reference, which is several MB. That is more than 64 × 13.9 KB, so HarfBuzz silently ignores the whole GSUB. Padding every rule set with one unique unreachable rule makes the real bytes large enough, and then it loads. P = 5000 with V = 100 fails even padded: about 50 aliases of a body with internally shared rules is too many. **Rule of thumb: total bytes walked (references expanded) ≤ 64 × real GSUB bytes.** A generator should check this offline. 5000 distinct bodies are not possible either, because of the fontTools packing limit (I).
- **A pipeline that does not fire is almost free.** With 1000 passes, text containing none of the glyphs in the lookups' coverage costs 8.9 / 16 / 84 µs at len 30 / 300 / 3000, against 1.4 / 8 / 76 µs with no GSUB. That is a fixed overhead of about 8 µs, thanks to the digest skip.
- `max_ops` was not binding here. A pass costs about 10 firings × 3 ops at len 30, far below 4096 × 30.
- **The constant-pass adder (§11.1)** takes 3.6 µs for `777+888=` and 104 µs for 30+30 digits (MAX_DIGITS = 30). With MAX_DIGITS = 100 it takes 1.06 ms for 100+100 digits. Its PAIR pass tries up to 10N Format-3 subtables per digit, so it is O(N²) per expression and could be optimized.
- Build time with the programmatic otTables builder: 0.2–65 s, dominated by fontTools packing. With feaLib, 1000 passes took 64 s, and 6000 passes did not finish in 10 minutes.

Commands: `python3.12 bench_perf.py` runs every configuration. `python3.12 bench_perf.py base0 main50 pad1000` runs only the named ones. The untriggered timing came from `shape_py(path, 'Z'*length, 300)` on the same fonts.

## 9. Q8 — Lookup flags for variable-distance context; recursion

### 9.1 Skipping an arbitrary number of glyphs (VERIFIED, `t8_flags_recursion.py`, `t10_misc.py`)

```fea
table GDEF { GlyphClassDef [a b p q x y c], , [m n], ; } GDEF;
lookup L { lookupflag IgnoreMarks; sub a' b by x; } L;          # "a"+"m"*50000+"b" -> x m*50000 b
lookup L { lookupflag IgnoreMarks; sub b a' by x; } L;          # backtrack: "b"+"m"*1000+"a" -> b m*1000 x
@VISIBLE = [m];
lookup L { lookupflag UseMarkFilteringSet @VISIBLE; sub a' m by x; } L;
                                    # "a"+"n"*500+"m" -> x ...   "anb" -> unchanged (n skipped, b is not m)
markClass m <anchor 0 0> @MC1; markClass n <anchor 0 0> @MC2;
lookup L { lookupflag MarkAttachmentType @MC1; sub a' m by x; } L;   # "annnnm" -> x n*4 m
```

**Reclassifying glyphs mid-pipeline works, even inside one pass:**

```fea
lookup TOMARK { sub a by m; } TOMARK;
lookup L { lookupflag IgnoreMarks; sub p' q by x; } L;      # "paaq" -> x m m q   (later lookup)
lookup L { lookupflag IgnoreMarks; sub p a' by m; } L;      # "paaaa" -> p m m m m (same pass: backtrack
                                                            #  skips the marks this pass just created)
```

This is SOURCED in `_set_glyph_class` (`hb-ot-layout-gsubgpos.hh:886`): `replace_glyph*` resets the glyph properties from GDEF.

**Side effect:** without GPOS, HarfBuzz gives GDEF marks zero advance and a fallback offset (`hb-shape` shows `m=1@-500,0+0`). That makes marks ideal for *invisible* state glyphs, but visible result digits must be bases when shaping ends.

**Is this cheaper digit pairing?** Partly. Mark-skipping makes a rule see "the nearest glyph that is not skipped", at any distance. That works when exactly one candidate partner is visible, for example "is there an `=` anywhere to the right?" or "the next unprocessed digit". Pairing *column i of A with column i of B* still takes one pass per column with mark-hiding, because every pass can hide only the pair it just consumed. **Fixed-distance context (§11.1) does better.** Pairing becomes one pass with no marks at all.

### 9.2 Context lengths (VERIFIED)

| Rule | Length | Result |
|---|---|---|
| `sub a' [a b]×L p by x;` | lookahead L = 63, 64, 65, **200** | matches at the exact distance and not at L-1 ✓ |
| `sub p [a b]×L a' by x;` | backtrack L = 63, 64, 65, **200** | ✓ |
| `sub a' lookup TOX b'×(L-1);` | input L = 64 | ✓ |
| same | input L = **65** | **no match** (`HB_MAX_CONTEXT_LENGTH`, `hb-ot-layout-gsubgpos.hh:1384`) |

### 9.3 Self-recursion as a loop (VERIFIED, `t8e_recursion.py`)

```
Lookup0 TOB: a -> b      Lookup1 REC: ChainContext fmt3, input [a][a], records (0 -> TOB), (1 -> REC)
Lookup2: c -> y (forward Type 1)      Lookup3: rsub e' by f (Type 8)      feature = [REC, Lookup2, Lookup3]
```

| Text | Output (14.2.1 = 15.0.0) |
|---|---|
| `a`×10 `c e` | `b*9 a y f`: one top-level match looped 9 times |
| `a`×65 `c e` | `b*64 a y f`: 64 levels |
| `a`×66 `c e` | `b*64 a*2 c f`: **nesting limit hit**. `c` → `y` did **not** run, `e` → `f` (Type 8) did, hb_shape_full = FALSE |
| `a`×200 `c e` | `b*64 a*136 c f` |

So recursion gives a bounded loop of at most 64 iterations (6 in HarfBuzz ≤ 2.x). Overflowing it is fatal from 12.0 on. Each level also costs 1 `max_ops`. Type 8 cannot be recursed into.

## 10. Q9 — Other engine facts that matter

1. **Type 8 lookups keep running after a buffer failure** (SOURCED: `apply_backward` has no `successful` check. VERIFIED in §7.3 and §9.3). A Type 8 pass placed last could act as a "sanity scrubber" that blanks a half-computed result. Forward lookups cannot do that once the buffer has failed.
2. **Lookups with no matching glyph are almost free.** `accel->digest.may_intersect (buffer->digest)` (`hb-ot-layout.cc:2040`) skips a whole lookup when no glyph in the buffer can match it. Ordinary text without `=` therefore pays very little for a large calculator GSUB.
3. **Default-ignorables inside the expression (INFERRED, `matcher_t::may_skip`, `hb-ot-layout-gsubgpos.hh:458-470`).** During context matching, ZWJ, ZWNJ (with auto-zwnj) and other default-ignorable characters are `SKIP_MAYBE`. They are skipped unless they match the context element. An "ANY" coverage that includes `.notdef` or the glyph they map to would count them. That shifts fixed-distance pairing, so the validation pass should reject expressions that contain them.
4. **unsafe_to_break:** every successful context match flags its span as unsafe-to-break (spans up to 255). That is correct behaviour: it tells line breakers and word caches that the whole expression must be shaped as a unit.
5. **Script and stage:** DFLT alone was enough for Common-script digits and operators in every test. Lookups from `ccmp`, `rlig`, `calt`, `liga` etc. are merged into one stage and run in index order. Complex shapers (Arabic, Indic, USE) add pauses between their own features. Putting all lookups in one feature such as `rlig` (required, cannot be turned off by CSS `font-variant-ligatures`) keeps them in one stage.
6. **The input sequence limit (64) does not constrain arithmetic**, because the input is always one glyph. Only backtrack and lookahead grow, and they have no limit.
7. **Older engines:** HarfBuzz 2.6.x allowed a nesting depth of only 6 and `max_ops = max(64·len, 1024)`. Designs that use one nesting level and few nested calls per glyph, like the constant-pass adder (§11.1, about 1 nested call per digit), stay far below even those limits.

## 11. Implications for the design

### 11.1 Constant-pass addition (VERIFIED prototype, `t9_constant_pass_addition.py`)

Positions in `<a_n … a_1> + <b_m … b_1> =`: a_i sits at index n-i and b_i at index n+1+m-i. **The distance is always m+1, whatever i is.** That gives this pipeline:

1. **TAG** (one Type 8 lookup, R→L, 3N subtables):
   - `d_x' [eq]` → `B_x_1`
   - `d_x' [B_*_p]` → `B_x_{p+1}`
   - `plus' [B_*_m]` → `OP_m`
   - `d_x' [OP_m | A_*_m]` → `A_x_m`

   Because Type 8 lookahead sees output from the same pass, the operator learns m = |B| from the leftmost B digit, and every A digit learns m from the operator, **in the same pass**.
2. **PAIR** (one Type 6 lookup, L→R, 10N+1 Format-3 subtables). For each m and y: input `[A_*_m]`, lookahead `ANY×m` then `[B_y_*]`, nested `ADD_y` (A_x_m → S_{x+y}). A fallback subtable sends unpaired digits to `ADD_0`.
3. **CARRY** (one Type 8 lookup, 2 subtables): `S_v' [R_*_1]` → R_{(v+1)%10, (v+1)/10}, otherwise R_{v%10, v/10}.

| MAX_DIGITS | Glyphs | Lookups | Subtables | Font size | Build time | Random cases (|B| ≤ |A|) | Mismatches |
|---|---|---|---|---|---|---|---|
| 30 | 682 | 13 | 403 | 56 KB | 0.4 s | 2000 | **0** |
| 64 | 1396 | 13 | 845 | 138 KB | 1.8 s | 2000 | **0** |
| 100 | 2152 | 13 | 1313 | 254 KB | 7.9 s | 2000 | **0** |

`hb-shape` 14.2.1 spot checks: `129+871=` → `R_0_1 R_0_1 R_0_1 OP_3 B_8_3 B_7_2 B_1_1 eq` = 1000. `999…9 (30 nines)+1=` → 10^30.

The same trick moves the result into the slots after `=`, also in one pass. Slot s_j is a constant distance from its column: K+1 back to b_j, or m+K+2 back to a_j, where `=`/slots learn m with a forward rule `B_*_m ANY×(m-1) eq'`. The case |B| > |A| mirrors it: B digits look back m+1. Not done in the prototype: validation, slot copy, the |B| > |A| case, subtraction, leading zeros, display. Those are design-agent work; every mechanism they need is verified above.

### 11.2 Budget checklist for any pipeline
- Total subtables (aliases counted) ≤ 16,383. Use one Format 1/2 subtable per pass where possible, or Format 3 only for genuinely different coverage patterns.
- Distinct lookups ≤ about 3,300 with the fontTools packer. Each aliased body ≤ about 60 uses (byte budget).
- Nested calls times span, summed over all passes, must stay well under 4096 × input length. Aim for more than 10× headroom, because exhaustion is silent and partial.
- Nesting depth 1. No recursion.
- Do not rely on feaLib for big pipelines. Generate otTables directly with explicit shared setter lookups, and wrap everything in Extension lookups.
- Remember that lookup order = LookupList index order, not feature order.

## 12. Reproduction commands

```sh
cd /private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics
python3.12 t1_t2_ripple.py             # Q1/Q2 direction semantics, 200-glyph ripples
python3.12 t3_ignore_order.py          # Q3
python3.12 t4_classes_multiple.py      # Q4 (K up to 20000)
python3.12 t5_dedupe_order.py          # Q5 dedupe + index order
python3.12 t5c_sharing.py; python3.12 t5d_shared_offsets.py   # Q5 fontTools sharing
python3.12 t6_max_ops.py 6000 chain    # Q6 max_ops exhaustion table
python3.12 t6_max_ops.py 6000 single   # Q6 sanitizer byte-budget failure (GSUB dropped)
python3.12 t6b_sanitize_limits.py      # Q6 16384-subtable and aliasing limits
python3.12 t8_flags_recursion.py       # Q8 flags, reclassification, context lengths
python3.12 t8e_recursion.py            # Q8 recursion / nesting limit
python3.12 t9_constant_pass_addition.py 30   # constant-pass adder (also 64, 100)
python3.12 t10_misc.py                 # MarkAttachmentType, NULL deletion, max_len overflow
python3.12 bench_perf.py               # Q7
# source
git -C hbsrc show 14.2.1:src/hb-limits.hh ; grep -n "Sort lookups" hb1421/src/hb-ot-map.cc
```
