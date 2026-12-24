# v3-compact: a smaller GSUB with the same shaping, and a three-digit divisor (K = 3)

Branch `v3-compact`, started from `origin/v3-rc` (bb803a0) and rebased onto the `v3.0` tag (9816c9d) before the
final measurements. It changes neither `v3-rc` nor `main`, merges nothing and tags nothing.
Labels: **MEASURED** means built and run on this machine (uharfbuzz 15.0, the six rt4probe / hbshape builds
2.6.4 to 15.2.0, CoreText on macOS 14.6). **ESTIMATE** means argued on paper. Every font was built with
`SOURCE_DATE_EPOCH=1798000000`.

The user's two questions: (1) can multi-digit division take divisors of 3 or more digits, and (2) can the font
file get smaller? The coordinator split the work: this note covers **A** (GSUB compaction with identical
behaviour) and **D** (K = 3 with the trims of research/v3-div-v2.md §7). The agent `v3-size` owns B (post
names), C (vmtx, glyf, cmap) and E (the Lite build). The few B, C and E numbers measured here before the split
are in §5, labelled.

**Default build unchanged.** With the new flags off, `build_font.py` gives the v3.0 fonts byte for byte: all
six files (TTF and WOFF2 of Regular, Strict, LCD) md5-identical to the tag (Regular TTF `4c657c8f…`, WOFF2
`a2144a10…`; MEASURED after the rebase; before it, the same held against v3-rc). v3.0 changed only `name` and
`head` against v3-rc: rebuilt on v3.0, the candidate fonts below have GSUB, GDEF, glyf, cmap, post and hmtx
byte-identical to the builds the tests ran on (MEASURED), so every shaping result carries over.

## 0. Answers in short

1. **Divisors of 3 digits: yes, prototyped and verified (K = 3).** The worst growth drops from 68.8× to
   **63.2×** (target 64×), the subtable count stays inside the 8 sanitizer walks only together with the
   compaction of §1 (1,990 / 1,991 subtables; 2,048 is the limit), and every correctness and abort suite run
   on it passed (§2.3). **4 digits: no.** Even with every trim of §7 of the division note, `1/10=` at K = 4 is
   324 glyphs, 64.8× (ESTIMATE from the exact formula; 72.4× with the trims built here, MEASURED).
2. **A smaller file through GSUB: hardly.** No GSUB rewrite that keeps every shaping identical makes the WOFF2
   noticeably smaller: the best measured is −168 B (0.3%, removing the Extension wrappers), and the subtable
   merges cost +52 to +828 B of WOFF2 because brotli compresses the many similar small subtables about as well
   as, or better than, fewer large ones. (The WOFF2 deltas move by a few hundred bytes with unrelated tables:
   against v3-rc the same fonts measured −476 B and +184 to +924 B. Treat anything under 1% as noise.)
   What compaction buys is **subtables**: −148 (2,042 → 1,894), which is the headroom K = 3 needs. The big size win is outside GSUB: the `post` glyph names (−5,148 B WOFF2, 8.8%, §5; `v3-size` owns
   that, and D49's PDF text layer depends on the names).

## 1. A: GSUB compaction, behaviour identical

### 1.1 Where the GSUB bytes and subtables are (MEASURED, Regular)

- 2,042 subtables: **1,783 are Type 8** (reverse chaining), 139 Type 6, 81 Type 1, 37 Type 2, one Type 3 and one
  Type 4. A Type 8 subtable holds exactly one rule (one context), so the Type 8 count is the rule count.
- Bytes: the Type 8 headers and arrays are about 229 KB of the 303 KB: 46,805 coverage offsets in backtrack and
  lookahead (94 KB) and the substitute arrays (about 117 KB; MUL_CSA alone 61 KB, 101 rules of about 300 glyphs
  each). The coverage tables themselves are only 8.3 KB: 533 distinct coverages, **already shared** by the
  compiler (fontTools uses the HarfBuzz repacker with `shareExtension`, so identical coverages are stored once
  across Extension subtables). The Extension records cost about 21 KB.
- The largest lookups: MUL_CSA 66 KB, KDIV_CASCADE 31 KB (409 subtables), KDIV_FREAD 19 KB, FETCH_1L..4L 39 KB,
  KDIV_COPY and KDIV_QREAD 12 KB each (220 subtables each).
- Identity substitutions (g → g): 1,788 of 64,094 mappings. Dropping them is not behaviour-identical (an identity
  match stops later subtables for that glyph), so they stay.

### 1.2 What each technique does (MEASURED, Regular; WOFF2 with the shipped name table)

| Regular | glyphs | subtables | GSUB B | WOFF2 B | Δ WOFF2 | worst growth | sanitizer walks |
|---|---|---|---|---|---|---|---|
| v3.0 shipped (K = 2) | 4,005 | 2,042 | 303,168 | 58,592 | 0 | 59.6× | 8 (MEASURED) |
| `--compact-gsub reverse` | 4,005 | 1,987 | 301,720 | 58,644 | +52 | 59.6× | 8 (by count) |
| format 3 → 2 only | 4,005 | 1,949 | 305,348 | 59,420 | +828 | 59.6× | 8 (by count) |
| **`--compact-gsub all`** | 4,005 | **1,894** | 303,500 | 59,252 | +660 | 59.6× | **8 (MEASURED, 11.56%)** |
| Extension unwrapped (experiment) | 4,005 | 2,042 | 295,474 | 58,424 | −168 | 59.6× | 8 (by count) |
| all + unwrapped (experiment) | 4,005 | 1,894 | 298,098 | 59,148 | +556 | 59.6× | 8 (by count) |

All sizes MEASURED with `measure_sizes.py`, every font given the v3.0 Regular name table so that only the
technique differs. "By count": walks = ⌊16,384 / subtables⌋, the rule `measure_sanitizer_budget.py` confirmed
on every font it was run on (D56).

- **Type 8 merges (`--compact-gsub reverse`).** Subtables with the same backtrack and lookahead coverages and
  disjoint inputs become one subtable. A rule may move earlier only past subtables whose input coverage does not
  meet its own, so for every glyph the first subtable that can match it is unchanged. −55 subtables, −1.4 KB
  GSUB, but +52 B WOFF2. Few rules qualify: in KDIV_COPY, CASCADE, QREAD, FREAD and the EQ passes every rule's
  context carries information (a digit at a distance), so no two share one.
- **Type 6 format 3 → format 2 (`--compact-gsub all`).** feaLib picks the smallest format by bytes, not by
  subtable count, so CONFIRM's 100 rules are 100 format 3 subtables. A run of format 3 subtables becomes one
  class-based subtable when, in each role (backtrack, input, lookahead), the coverages are pairwise equal or
  disjoint; every coverage becomes one class and class 0 stays unused, so a glyph is in class c exactly when it is
  in that coverage, and the rules of one first class keep their order. −93 subtables, +2.2 KB GSUB, +828 B WOFF2.
- **Both: −148 subtables (2,042 → 1,894, 11.56% of the cap)**, GSUB +332 B, WOFF2 +660 B (Strict: −150, 2,045 →
  1,895, GSUB +2.9 KB, WOFF2 +308 B). Still 8 sanitizer walks (a ninth
  needs ≤ 1,820).
- **Extension unwrapping** (an experiment in `measure_sizes.py`, not a build option): with every lookup unwrapped,
  the packer had to promote 55 of 163 lookups back to Extension to fit the 16-bit offsets. −7.7 KB GSUB but only
  −168 B WOFF2; together with the merges +556 B WOFF2. D8 chose all-Extension for safety; −0.3% does not justify
  a mixed table on CoreText and DirectWrite, which have not been tested with one. **Not recommended.**
- **Class-based contexts for Type 8:** impossible. Type 8 has only format 1 (coverage-based). Turning a Type 8 pass
  into a forward Type 6 with class rules would merge hundreds of rules but breaks D32's abort-immunity rule (every
  pass after the insertion is Type 8) and changes what every cut shows. Not a compaction.
- **otlLib compaction:** fontTools' `GPOS compact` mode covers GPOS PairPos only; for GSUB it already picks the
  smallest chain-context format and shares identical tables. Nothing more to switch on.
- **Feature-file restructuring:** the only subtable win in the feature file itself is grouping rules so feaLib
  can use one format 2 subtable, which is what the format 2 merge does after compilation. The grid trims (§2) use
  it on purpose: their 20 new PAD_OPERANDS rules end up in one subtable after compaction.

### 1.3 Is compaction behaviour-identical? (MEASURED: yes, on every check)

`--compact-gsub all` against the shipped fonts (the same glyph order; only GSUB differs):

| check | Regular | Strict |
|---|---|---|
| uharfbuzz 15.0: every line of `test_harfbuzz`'s suites (exhaustive included) × default, ss01, ss02: glyph IDs, clusters, advances, offsets, success flag, **and glyph flags** identical (`diff_shaping.py`) | 911,565 shapings, **0 differences** | 911,652 shapings, **0 differences** |
| six engines (rt4probe 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0), the abort corpus of `test_abort_engines`, plain and ss02 (the 24 sweeps): ops used with the first k lookups of rlig identical for every k, and every planned cut (every op of SEAL / REVEAL / REVEAL_EQ, 24 per other lookup) gives the same success flag, ops used, glyphs and clusters (`diff_engines.py`) | 182,741 cuts, **0 cost and 0 cut differences** | 194,290 cuts, **0 differences** |
| CoreText (`test_coretext`): Oracle; streams identical to HarfBuzz; growth | 3,580 / 3,580; 3,571 / 3,571; 59.6× | 3,580 / 3,580; 3,571 / 3,571; 49.83× |
| uharfbuzz forced aborts (`test_abort_safety`): the report against the shipped one | 16,714 aborted shapings, 0 WRONG; **every field identical** to the v3.0 report (outcomes, per-lookup hits, `=?` states) | 16,660, 0 WRONG; **every field identical** |
| sanitizer (`measure_sanitizer_budget`, hb-shape CLI agrees) | 1,894 subtables, 8 walks, 11.56% | 1,895 subtables, 8 walks, 11.57% |

Because the op accounting is identical at every lookup boundary and at every planned cut on all six engines,
the shipped font's abort verdicts carry over unchanged: 0 WRONG, 0 MISLEADING, 0 FALSE_MARK (D51, D55a, D57).
Why it holds: an engine checks a subtable's input coverage before its context, and neither merge changes which
context is tried for a glyph or how often. HarfBuzz 15.2 walks a format 2 rule set on its own fast path, which
skips glyphs with its own iterator and charges skipped runs (count / 32); on these fonts that costs exactly the
same ops as the format 3 subtables, as the 15.2.0 rows show. That is a measurement on this font, not a theorem:
a later grammar change must re-run `diff_engines.py`.

**Not covered by these checks:** DirectWrite and real Safari (never run on v3), and the D59 proof model (not
re-run on the compacted font; it reads the compiled lookups, so it would see the format 2 subtables).

## 2. D: K = 3 with the §7 trims (`--div-trim`)

### 2.1 What limits K, and which trims were built

A grid division `A/B=` of `1/10=` at K carries (3N + 46K + 146) glyphs for 5 characters: A padded to N = 20,
the operator, (|A| + 8) phase blocks of 5K + 15 glyphs, N − |A| null slots, B padded to K, '=', N quotient rods
and 10 decimal rods. K = 3 gives 344 glyphs, 68.8×; the target is 64× (320 glyphs).

The trims built (behind `--div-trim`, a variant-only flag):

1. **A is not padded for a grid division** (−(N − |A|) glyphs, −19 for `1/10=`). A new last subtable of
   PAD_OPERANDS calls a nested Type 1 lookup KDIV_UNPAD_A on the first digit of A when its lookahead is the
   other A digits and the grid operator: `aF{v}_{p}` → `aV{v}`, so PAD inserts no padding. KDIV_COPY gets one
   context-free fallback as its last subtable, `kdslot1..kdslot20 → kdnull`: a slot whose A position does not
   exist finds no padding to read. Why the fallback cannot hide a digit: PAD meets A's first digit before the
   operator, so a slot exists only after A has been converted, and every slot t ≤ |A| matches its digit rule.
   If the nested call is refused (HarfBuzz ≤ 11 after an exhausted budget), A is padded as before and the old
   pad rule makes the null slots.
2. **No dividend glyph in any phase** (−(|A| + 8) glyphs, −9 for `1/10=`). Row 1's c_0 carries the dividend
   digit itself (`kdvz{d}`, after FILL_B `kdvzf{d}_{b}`, 110 new glyphs replacing the 10 dividend glyphs).
   CASCADE computes c_0 with one context-free rule (it replaces 10 rules); row 1's c_j reads the previous
   phase's remainder at K + 3 instead of K + 4. FILL_B: row 1 copies b from the previous phase at stride K + 2
   (10 new rules placed first: the K + 3 rule would read one column off there), and the first phase reads B at K.
   The comparison, read and decide passes ignore ligatures, and the dividend glyphs were ligatures, so none of
   their distances change.

Not built: sizing the null slots and the quotient rods to |A| (−38 more). Their constant distances are what
QREAD, RREAD and FREAD read by; sizing them to |A| would need per-|A| rules (about 20× the read rules) or a new
layout. ESTIMATE: it is the only way to K = 4, and K = 4 still misses 64× (324 glyphs, 64.8×).

### 2.2 Results (MEASURED; "K3" = `--div-digits 3 --div-trim --compact-gsub all`)

| Regular | glyphs | subtables | GSUB B | WOFF2 B | Δ WOFF2 | worst growth (`1/10=`) | sanitizer walks |
|---|---|---|---|---|---|---|---|
| v3.0 shipped, K = 2 | 4,005 | 2,042 | 303,168 | 58,592 | 0 | 59.6× | 8 |
| K = 2, trim + all | 4,105 | 1,898 | 306,756 | 59,600 | +1,008 | 54.0× | 8 (by count) |
| K = 3 | 4,026 | 2,134 | 313,688 | 60,452 | +1,860 | **68.8× ✗** | **7 ✗** (by count) |
| K = 3, all | 4,026 | 1,986 | 314,188 | 60,232 | +1,640 | **68.8× ✗** | 8 (by count) |
| K = 3, trim | 4,126 | 2,157 | 316,738 | 61,212 | +2,620 | 63.2× | **7 ✗** (by count) |
| **K = 3, trim + all** | **4,126** | **1,990** | **317,464** | **61,160** | **+2,568 (+4.4%)** | **63.2×** | **8 (MEASURED, 12.15%)** |
| K = 4 | 4,047 | 2,226 | 326,614 | 61,996 | +3,404 | **78.0× ✗** | **7 ✗** |
| K = 4, trim + all | 4,147 | 2,082 | 329,638 | 62,808 | +4,216 | **72.4× ✗** | **7 ✗** |

Strict K = 3 trim + all: 1,991 subtables (8 walks MEASURED, 12.15%), GSUB 320,470 B, WOFF2 61,184 B (+2,272
against Strict v3.0); worst growth 52.83× (`=1/97=`, CoreText). LCD: GSUB byte-identical to Regular (as in v3.0),
WOFF2 61,248 B (+2,360).

**Only the combination works:** the trims bring the growth under 64× but add 23 subtables (2,157: one walk
lost), and the compaction alone keeps 8 walks but not the growth. The trims add 100 glyphs (110 c_0 glyphs minus
the 10 dividend glyphs) and one lookup (KDIV_UNPAD_A).

Cost at K = 3 (MEASURED, `measure_div_v2.py`, uharfbuzz 15.0 and the hbshape builds; shipped figure first):

| | shipped K = 2 | K = 3 trim + all |
|---|---|---|
| time `1/10=` / `1000/37=` / `84/12=` | 0.63 / 0.82 / 0.72 ms | 0.86 / 1.10 / 0.96 ms (+35%) |
| time 20 digits / 2 digits; 20 digits / 3 digits | 1.85 ms; not a grid | 2.40 ms; 2.45 ms |
| time 10 × `1000/37=` in one line | 7.5 ms | 10.1 ms |
| one-digit division, `+`, 16×16 multiply | unchanged | unchanged (±2%) |
| worst ops share 2.6.4 / 14.2.1 / 15.2.0 | 11.3% / 22.0% / 2.2% | 11.6% / **28.9%** / 3.2% |
| packed line limit on 2.6.4: `1/97=` / `1000/37=` / `12345678901234567890/77=` copies before the first blank | 28 / 23 / none in 80 | 26 / 21 / **10** |
| packed line limit on 14.2.1 and 15.2.0 | none in 80 | none in 80 |
| `1/256=`, `1/7777=` | not a grid (typed text) | `1/256=0.00390625` (52.67×); `1/7777=` typed text |

The 14.2.1 worst share (28.9%) comes from a random 11-digit ÷ 3-digit line, a case K = 2 cannot run; the budget
still has 3.5× headroom. The new 2.6.4 limit for long dividends is max_len, not the op budget (ESTIMATE from the
constants: HarfBuzz 2.x allows max(32 × input, 8,192) glyphs; a 20-digit ÷ 2-digit division now grows 36.12×
instead of 31.42×, so ten of them in one line pass 8,192). The result is a blank line, never a wrong digit (D38).

### 2.3 Correctness and abort safety of K3 (MEASURED)

All on the `K = 3 trim + all` fonts, Regular and Strict, the same suites and seeds as the v3.0 release run:

| check | Regular | Strict |
|---|---|---|
| `test_div_v2` (K = 3): random 3,000, lengths, edges, overflow, multi, every B of 1–3 digits (1,980), exhaustive \|A\| ≤ 3 × \|B\| ≤ 3 (134,200), context, ss02, with the independent property check (126,587 / 126,582 checked divisions) | 150,110 / 150,110, 0 aborts | 150,110 / 150,110, 0 aborts |
| `test_harfbuzz` with `--exhaustive` (the whole regression, guards and `=?` included) | 471,988 / 471,988, 0 aborts | 472,033 / 472,033, 0 aborts |
| `test_coretext`: Oracle; streams identical to HarfBuzz; worst growth | 3,580 / 3,580; 3,571 / 3,571; 63.2× | 3,580 / 3,580; 3,571 / 3,571; 52.83× |
| `test_abort_safety` (uharfbuzz, burners through every lookup incl. KDIV_UNPAD_A's caller) | 17,283 aborted shapings, **0 WRONG**, 0 pending; `=?` 0 MISLEADING, 0 FALSE_MARK | 17,301, **0 WRONG**; 0 MISLEADING, 0 FALSE_MARK |
| `test_abort_engines` (12 sweeps per style: 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1, 15.2.0 × plain, ss02) | 185,601 cut shapings, **0 WRONG**, 0 MISLEADING, 0 FALSE_MARK; pending blocks only on 15.2.0 (3,938) | 197,288, **0 WRONG**, 0 / 0; pending only on 15.2.0 (4,286) |

The new cut points behave like the old ones: on HarfBuzz ≤ 11 an exhausted budget refuses the nested
KDIV_UNPAD_A call, A stays padded and the original pad rules of KDIV_COPY apply (no WRONG in those sweeps).

`test_div_v2` at K = 3 covers |B| = 1 to 3 (one-digit B keeps D55) and |B| = 4 shows nothing. The quick K = 2 trim
run (300 cases per section, `T2`) also passed, 0 aborts; the full K = 2 trim run was not done, because K = 2 with
the trims is not a candidate (it only saves growth that K = 2 does not need).

Not run on K = 3: `run_all.sh` (it builds the default fonts, which stay K = 2; test_invariants and the coverage
report would list the new glyphs and lookup as expected differences), real Safari, DirectWrite, the D59 proof
model, a red-team round.

## 3. Recommendation

**v3.0 (released): no change.** The tag stays as it is. The compaction is proven behaviour-identical on
every engine available here, but it does not make the file smaller (WOFF2 +0.5% to +1.1%), so there is no reason to
reissue the v3.0 fonts with it. Keep `--compact-gsub` as a tool for when subtables, not bytes, are the limit.

**v3.1: K = 3, built with `--div-digits 3 --div-trim --compact-gsub all`, if the user wants three-digit
divisors.** It is the largest K that meets both limits (63.2× ≤ 64×, 1,990 ≤ 2,048 subtables, 8 walks), it passed
every correctness and abort suite run here with 0 failures and 0 WRONG, and it costs +2.6 KB WOFF2 (+4.4%) and about
35% more time per grid division (still about 1 ms). Before it becomes the default:
1. make `--div-trim` a default-capable option (today it needs `--variant-name`) and update `test_invariants`, the
   coverage report and the D58 text (K, growth, subtables);
2. run `run_all.sh --parallel` with real Safari, the D59 proof model and a red-team round on the K = 3 font;
3. record the decision (a D-entry: K = 3, the two trims, the compaction, and the 2.6.4 packed-line limits).

**K = 4: not reachable** within 64×, even with every trim on paper (64.8×), and it would also lose the eighth
walk (2,082 subtables after compaction).

**File size:** GSUB rewrites are not the lever. The large, measured win is the `post` glyph names (−5.1 KB,
−8.8%), which `v3-size` owns and which must keep D49's PDF text layer working.

## 4. Risks

1. **Sanitizer margin.** K = 3 at 1,990 subtables leaves 58 below the 2,048 that keeps 8 walks (v3.0 today
   leaves 6). Any v3.1 feature that adds more than 58 subtables loses a walk; re-run `measure_sanitizer_budget.py`
   on every build.
2. **The compaction depends on measured, not proven, op equality on HarfBuzz 15.2.** The format 2 path charges
   skipped glyphs through its own iterator; on these fonts the cost is identical at every lookup boundary and
   every cut (MEASURED), but a grammar change or a new HarfBuzz could differ. Re-run `diff_engines.py` and
   `diff_shaping.py` against the previous font whenever the compaction is on.
3. **Trim assumptions.** (a) KDIV_COPY's last-resort rule makes a null slot for any slot without an A digit; it is
   safe because PAD converts A's first digit before the operator (argued in §2.1, and exhaustive |A| ≤ 3 plus random
   |A| ≤ 20 pass). (b) The nested KDIV_UNPAD_A call is a new cut point; a refused call falls back to the padded
   path, which the sweeps on 2.6.4 to 11.0.0 exercised with 0 WRONG.
4. **HarfBuzz 2.x packed lines.** A line of 10 or more twenty-digit divisions by 2 or 3 digits is blank on 2.6.4
   (max_len), where v3.0 computes 80. Fail-closed, but a visible regression for old engines.
5. **Tests that still assume K = 2 or no trim** (`test_invariants`, the coverage report, D58's numbers) would flag
   the K = 3 build until updated; the K = 3 font has not been through `run_all`, Safari, DirectWrite or a red team.
6. **Strict GSUB grows with the compaction** (+2.9 KB raw); harmless for WOFF2 (+308 B) but it shows the format 2
   choice is not always smaller in bytes.

## 5. Numbers measured before the scope split (B, C, E: owned by `v3-size`)

MEASURED on the v3-rc Regular font (WOFF2 58,228 B; v3.0 is 58,592 B with the OFL name table), WOFF2 by fontTools
with the shipped settings:
- `post` format 3 (no glyph names): WOFF2 58,228 → **53,080 B (−5,148 B, −8.8%)**, TTF −64.6 KB. Caution: D49
  (RT4-C C-1) exports every glyph as `uniXXXX.<name>` because Quartz-made PDFs (Safari/WebKit print, Firefox on
  macOS) build their ToUnicode map from the post names; format 3 would bring back the garbage text layer that
  `test_pdf_text` checks. A shorter naming that keeps the `uniXXXX` / AGL part is the safe variant.
- `vmtx` + `vhea` removed: −628 B WOFF2. They were added by D49 (RT4-C C-7) for upright vertical text (Chrome,
  Firefox): `12+30=` was 7,040 px tall without them.
- `glyf`: the 2,453 hidden glyphs are already empty (0 bytes); 5 zero-advance glyphs have outlines (292 B).
  44 groups of identical simple outlines (look-alike blockers: Latin, Greek, Cyrillic, Roman numerals) could be
  composites: about −5.5 KB TTF, ESTIMATE well under 1 KB WOFF2.
- Lite (`--div-digits 0`, Regular): 3,410 glyphs, 744 subtables, GSUB 189,274 B, WOFF2 39,372 B with the v3-rc
  name table.

## 6. Files

- `glyphcalc/src/gsub_compact.py`: the two merges (`compact_gsub`).
- `glyphcalc/src/build_font.py`: `--compact-gsub off|reverse|all` (default off) and `--div-trim` (variant only);
  `div_growth_ratio` knows the trims.
- `glyphcalc/src/div_grid.py`, `gsub_program.py`, `glyph_inventory.py`, `constants.py`: the trims, all behind
  `div_trim` (default False).
- `research/artifacts/v3/compact/`: `diff_shaping.py`, `diff_engines.py`, `measure_sizes.py` and `results/`.
