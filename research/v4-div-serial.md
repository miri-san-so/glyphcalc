# v4 serial long division (D68): divisors of 2..20 digits on one register

Branch `v4-div`, from `v4-merge80` `19596c7`. v4 work in progress, not merged, not released. Decision D68 in `DECISION-LOG.md`.
Labels: MEASURED (run on this machine), ESTIMATE (argued), INFERRED (follows from a measurement plus an argument).
Code: `glyphcalc/src/div_serial.py` (new); small hooks in `gsub_program.py` (`division()`), `glyph_inventory.py` (`division_module()`,
the layout lane in `layout_lane_modules()`), `constants.py` (`SERIAL_*`, `serial_lookups()`, `top_level_lookups`) and `build_font.py`
(`--div-path`). The glyph order comes from the shared v4 layout (`glyph_blocks.py`, branch `v4-layout` `53fb99c`, merged).

**Final state of the branch** (`v4-div` head; MEASURED): Regular 1,273 / Strict 1,274 subtables; 6,968 glyphs; WOFF2 62,588 / 62,672 B
(v3.4 60,192); `1000/37=` 295..309 us against v3.4's 442..451 in the same runs; 0 serial passes walk a line without a 2..20-digit
division; equal output to v3.4 on 2,123,200 short-divisor lines per style; 52,066 / 52,066 long-divisor lines equal to the oracle per
style; sanitizer 9 walks. Combined-font figures (with D67's register): TODO, on the v4 release candidate.

## What the user decided (J1..J7)

| Typed divisor | Plain | `ss02` |
|---|---|---|
| 1 digit | D55, unchanged | D55, unchanged |
| 2..3 digits | v3.4's display: the exact decimal with the repetend barred when it ends or repeats within 8 digits, else 8 cut digits and the marker | `q r rem` (v3.4) |
| 4..20 digits | the exact decimal when it ends within 8 fraction digits (`1/1250=0.0008`, no marker); else 8 truncated digits and the cut marker (`1/1234=0.00081037…`, `0.00000000…` when they are all 0); no repetend bars; a remainder of 0 shows the integer | `q r rem` |
| all zeros, any length up to 20 | E | E |
| more than 20 (leading zeros count) | nothing | nothing |

A 4..20-digit typed divisor computes by value (`1/0001=1`). The style follows the typed length (`12/012=1` uses the 2..3-digit style).
`=?` is unchanged.

## The machine

The grid built one row of cells per dividend digit and per trial (K grid). The serial path keeps one long-division register of
|B| + 1 cells and walks it through 28 places (20 integer, 8 fraction), all inside one cluster after the `=`.

1. **Front end.** TAG tags `=` of `A / B` with b = 2..20 typed digits of B as `kdEqT{b}` (one rule per length; a 21st digit leaves
   the operator outside every context, so nothing is tagged). CONFIRM confirms B's digits left to right (first digit, zero so far,
   confirmed) and the `=` as `kdEq{b}`, or `kdEq0` for B = 0 (E). Under `ss02` KDIV_FORM turns `kdEq{b}` into `kdEqR{b}`.
   PAD_OPERANDS keeps the grid's KDIV_UNPAD_A, so A is not padded. PAD spawns, after the `=`:
   `kstk0 X x 21 [queue of 28 places] end`, plus marks: the snapshot groups of phases 0..8 (2..3 digits, plain), the point and
   marker positions (4..20 digits, plain), or the `r` position (`ss02`).
2. **Loads.** KS_LOADB: raw cell X_k reads divisor digit 21 - k at a fixed distance of 23 glyphs (the operator gives B's leading 0;
   a cell beyond it reads nothing and KS_DELX deletes it). KS_LOADA: integer queue glyph j reads dividend digit 20 - j. KS_NLOAD makes
   the register cells. Each register cell is (own divisor digit b_i, its right neighbour's b_{i-1}, value), so every digit of 5B, 2B and B
   is local (carry-free).
3. **Walk, per place p = 1..28.** KS_SLIDE{p}: the register moves one glyph right; its top cell becomes quotient slot p, the queue head
   joins at the bottom. The slide is a forward format-2 chain lookup: the left neighbour is already rewritten, so its right b is the b
   this glyph takes (nested KS_SHIFT{b}); the top cell and the cell after it match as one two-glyph input (KS_TOPS / KS_TOPU, KS_SHIFT0);
   the next queue glyph becomes the head (KS_READY). Then four trials, 5B, 2B, 2B, B: KS_RIPPLE{p}_{i} (Type 8) ripples the borrow; KS_COMMIT{p}_{i} adds the
   weight to the slot and applies the trial when the top cell does not borrow. After place 20 + j (2..3-digit divisors, plain)
   KS_SNAP{j} copies the remainder r_j into phase j's holders.
4. **Readout.** KS_LZ and KS_FIN find the remainder's leading zeros and whether it is 0. For 2..3 digits, v3.4's KDIV_EQ0..8 /
   DECIDE / STATUS logic runs on the snapshots (KS_EQ0..8, KS_DECIDE, KS_STATUS): r_j = 0, r_j = r_{j-s}, first event, the status of
   each fraction slot. KS_SHOW turns slots, point, marker, `r` and remainder cells into hidden final glyphs. KS_DELM removes the machine.
5. **Completion proof.** Every one of the 280 gated passes advances the token `kstk` right after the `=`; only KS_DELM, the last pass,
   removes it, and only at its final value. SEAL seals from the `=` rightwards and is blocked while the token sits there, so a run cut
   anywhere before KS_DELM seals nothing (fail-closed): the shorter-run question of step A has a structural answer.

## Speed

### Step A gate (prototype, MEASURED unless marked)

| Gate | Need | Result | |
|---|---|---|---|
| `1000/37=` all-in | <= 473 us (v3.4 + 10%) | prototype 326 us plain, 308 us `ss02` (v3.4 436 / 422 us in the same run); all-in ESTIMATE 348 us | GO |
| 2..3-digit lines on HarfBuzz 2.6.4 | <= 80% of the budget | 35.3% plain (`88888888888/109=`, 361 ops), 27.1% `ss02` | GO |
| Gate 1 correctness | 0 failures | 990,000 exhaustive lines (A 0..999 x B 10..999), 634 edge, 6,000 random: 0 failures | GO |
| Gate 5 cut-short safety | 0 failures | 36,022 shapings on 6 engines: 0 WRONG / MISLEADING / FALSE_MARK (2,451 PENDING, 15.2 only) | GO |

The planned "run only |A| + 8 places" was measured as a dormant register over the dividend's leading zeros: 435 us against 421 us
without it (MEASURED). The cost is per glyph and per lookup, not the trial work, so it was dropped. What made the prototype fast:
the loads read at distance 22 instead of 65 / 86 (the rods are marks, the cells ligatures), a ready queue head (only the head sits in
SLIDE's cell subtables), no blank rods.

### The HarfBuzz digest and the glyph layout

HarfBuzz skips a lookup when the digest of its coverage misses the digest of the glyphs in the buffer. One part of the digest keys on
the glyph ID's 64-ID block mod 64 (shift 6). The first production build appended the 3,500 machine glyphs after the shipped ones; they
filled almost every block number, so no serial pass was ever skipped and every line got slower (`12+34=` 56 -> 182 us; HarfBuzz skipped
7 of 309 lookups; MEASURED).

The first fix placed the machine glyphs in free digest blocks inside the lane (`place_entries`, 5,838 `ksgap` fillers,
WOFF2 72.8 KB; `0d84419`). It is replaced by the v4 shared layout (`glyph_blocks.py`, branch `v4-layout` 47877dd merged,
`research/v4-glyph-blocks.md`): `div_serial.layout_categories` tags the 3,000 register and trial cells `D/C` and the other 991 machine
glyphs `D/S`; the front-end glyphs (B digits, `=` forms, operators) stay F; D55's one-digit glyphs are D (the layout's default). The
planner gives each label residues of its own (Regular: 2 laps, F 25, D 4, D/S 4, D/C 31 residues, 414 fillers; MEASURED from
`build/*.stats.json`). `test_invariants` check 2 "serial digest" now checks the partition (`glyph_blocks.check_partition` on the font's
own IDs and `<font>.layout.json`) and that every serial pass starts only at D glyphs.

Re-merge of the fixed layout (v4-layout `53fb99c`, F/S: front-end state glyphs get residues of their own; MEASURED, Regular):
2 laps, residues F 5, F/S 18, D 8, D/S 8, D/C 25, 158 fillers; 6,968 glyphs; WOFF2 Regular 62,588 B, Strict 62,672 B (v3.4 60,192);
subtables 1,273 / 1,274.

- Serial passes walking: 0 on every non-division line above and on `17/5=`; 280 on `1000/37=` and `1000/123=`.
- Walk set by name (`research/artifacts/v4-div/check/walk_set.py`, against v3.4): `hello world`, `a` x 400 and fox x 10 walk exactly
  v3.4's lookups. `Total: 12 items, 3 left.` walks 3 of v3.4's 12 (a subset). `129+871=` and `2+3+4=` walk CLOSURE and MUL_READ
  besides v3.4's; `1.5+2=` and the 20-digit `-` walk MUL_READ instead of REMAINDER; `7*5=` walks 15 of v3.4's 19; `17/5=` walks
  MUL_CSA and MUL_FILL_A0 instead of CLOSURE. (v4-merge80 gives the same differences: they come from the layout, not the serial path.)
- Absolute time against v3.4 (medians of 2,001 interleaved shapings): `hello world` +0.54 us, `Total: ...` -0.29, `17/5=` +0.33,
  `1.5+2=` +2.75, `129+871=` +3.37, `2+3+4=` +3.54, the 20-digit `-` +5.67, `7*5=` +8.92 us. `da17dc3` (in-lane placement, the same
  lookups): +0.5, +0.5, +0.6, +1.0, +1.3, +0.8, +2.0, +0.7 us. time_ops.py: `a` x 400 +6% / +2% (v3.4 / v4-merge80 baseline), fox x 10
  +3% / +1%; `1000/37=` -35%, `1000/123=` -31%.
- Why `7*5=` and the + - lines lost 2..8 us against `da17dc3`: per-glyph digest checks inside walked lookups (proto-mul's
  `false_pass.py`, emulated): subtable false passes `129+871=` 89 -> 1,628, `7*5=` 81 -> 1,298, 20-digit `-` 2,827 (v3.4 49). Almost
  all are F/S glyphs passing the subtable digests of FETCH_2..4 and NORMALIZE: `hpad1` / `hpad2` / `padH` on `129+871=`, `rodX` on
  `7*5=` (1,160 of 1,298). F/S has 18 residues here (D takes 41), so those front-end families share residues with FETCH's subtable
  coverage. A layout matter (proto-mul's planner), not a serial-path one: splitting `rodX` and the `hpad` family off F/S, or more laps,
  would be the candidates.
- `test_glyph_blocks --natural-dir` (natural build of the same commit) `--baseline-dir` (v3.4, `v4/layout/v34-base`): 20 / 20;
  0 differ on 48,009 shapings per style; check 5 (prose walks v3.4's lookups: exact on 3 lines, a subset on 5, 3 feature sets)
  passes in all three styles. v3.4's x-grid glyphs are F/S through `front_state_categories`; the serial lane has no junction.

Layout gates (MEASURED, Regular unless marked):

- Serial passes that walk the buffer (message callback, `research/artifacts/v4-div/check/serial_walkers.py`): 0 on `129+871=`,
  `1.5+2=`, `2+3+4=`, `7*5=`, a 20-digit `-`, `hello world`, `a` x 400, `Total: 12 items, 3 left.` and on the one-digit division
  `17/5=`; 280 on `1000/37=` and `1000/123=`. With D/S and D in the same residues, `17/5=` walked all 280.
- `D/C` against one `D/S` label for every machine glyph (speed.py, same run): `1000/37=` 309 against 334 us, `ss02` 241 / 261,
  `123/456=` 347 / 370, `1/1234=` 268 / 288, 20 / 20 digits 592 / 616; `da17dc3` (in-lane placement) 334 / 262 / 369 / 286 / 620.
- `time_ops.py` (interleaved medians, baseline v3.4 main checkout): `129+871=` +3%, `1.5+2=` +3%, `2+3+4=` +3%, 20-digit `-` +2%,
  `7*5=` +1%, `17/5=` +4%; `1000/37=` -27%, `1000/123=` -24% (a first run: +4 / +3 / +4 / +1 / +1 / +3%). Against `da17dc3`: +0..+2% on
  the non-division lines, -6% on `1000/37=` and `1000/123=`. Prose fails: `hello world` +324%, `Total: ...` +147%, `a` x 400 about
  +700%: 47877dd's reorder puts v3.4's multiplication grid glyphs (F, MUL_FILL_A and MUL_CSA's coverage) in the letters' residues, so
  2 to 5 front-end lookups walk prose (the known 47877dd problem; proto-mul's fix is pending, then this branch re-merges).
- `test_glyph_blocks --natural-dir` (a `--glyph-layout natural` build): 17 / 17 pass; same glyph names and clusters as the natural
  order on 16,003 lines x 3 feature sets per style, 0 differ.
- check4 div-long on the layout fonts: 52,066 / 52,066 ok, 0 `alt:`, 0 wrong, Regular and Strict. `--div-path grid` still rebuilds
  v4-merge80 byte for byte (3 TTF, 3 WOFF2).
- Sanitizer: 9 full walks fit, Regular and Strict. Full `test_invariants` (sanitizer included): 444 / 444.

### Production (MEASURED, uharfbuzz 0.57 / HarfBuzz 15.0.0, best of 5 rounds of 300 shapings, one run of `research/artifacts/v4-div/check/speed.py`)

| Line | v3.4 | v4-merge80 | v4-div |
|---|---|---|---|
| `1000/37=` plain | 441.9 us | 442.9 | 340.6 |
| `1000/37=` `ss02` | 429.6 | 429.8 | 268.5 |
| `123/456=` plain | 546.0 | 549.3 | 380.8 |
| `1/1234=` plain | 3.7 (no result) | 3.7 (no result) | 292.2 |
| `12345678901234567890/98765432109876543210=` | 22.5 (no result) | 22.7 (no result) | 638.5 |
| `1/7=` (D55) | 21.4 | 21.6 | 22.2 |
| `12+34=` | 55.1 | 54.9 | 56.3 |
| `123456*789=` | 185.0 | 186.3 | 186.7 |

The first production build (Type 8 slide, before the sanitizer fix below) measured 421 / 332 / 447 us on the first three lines and
625 us on a 20 / 20-digit line (median of 151 shapings, MEASURED). HarfBuzz skips 287 of the 309 lookups it starts on `12+34=`
(MEASURED, message callback, first production build; the lookup list is the same).

### The sanitizer budget (D21)

HarfBuzz drops the whole GSUB when its sanitizer runs out of budget: 16,384 subtables, or about 64 x the GSUB size in checked bytes,
counting a shared subtable once per lookup that lists it. The first production build fitted only 5 full walks (MEASURED,
`measure_sanitizer_budget.py`, binding limit the byte budget; 8 are required): fontTools stores the 28 identical Type 8 slides once,
but the sanitizer checks their 3,011-glyph substitute arrays 28 times, so one walk checked about 11.0 x the GSUB size (ESTIMATE,
`research/artifacts/v4-div/check/walk_cost.py`, every lookup compiled on its own: 4,329,148 bytes, 2,058,280 of them the slides).
The forward slide puts those arrays in nested lookups, which sit once in the LookupList and are checked once per walk: 9 full walks
fit in Regular and in Strict (MEASURED; binding limit still the byte budget; v3.4 and v4-merge80 fit 8, bound by the subtable cap).
The 4 x 28 ripples (Type 8, 1.54 MB per walk ESTIMATE) are now the largest share; they cannot be nested (HarfBuzz does not run a
Type 8 lookup from a contextual rule).

## Size

| | v4-merge80 | v4-div |
|---|---|---|
| Subtables Regular / Strict | 1,921 / 1,922 | **1,273 / 1,274** (cap for the x merge: 1,880 / 1,881; 1,609 / 1,610 with the Type 8 slide) |
| Lookups | 109 | 370 (315 top level) |
| Glyphs | 3,970 | 6,968 (3,991 serial machine, 158 layout fillers; 7,224 on 47877dd, 12,648 with the in-lane placement) |
| TTF Regular / Strict | 497,144 / - | 616,212 / 619,580 |
| WOFF2 Regular / Strict | 59,984 / - | 62,588 / 62,672 (v3.4 60,192 Regular: +2,396 B; 72,824 with the in-lane placement) |
| Combined font (with D67) | | TODO (v4 release candidate) |

Growth (peak glyphs / typed characters): 18.4x at worst (`1/10=`; ESTIMATE from the spawn formula, `div_serial.growth_ratio`,
in `build/*.stats.json`), against the 64x target.

## The flag

`build_font.py --div-path {serial,grid}`, default `serial`. `--div-path grid` builds v4-merge80's grid: with `SOURCE_DATE_EPOCH=1798000000`
it rebuilds the v4-merge80 TTF and WOFF2 of all three styles byte for byte (MEASURED). The display map names the path (`div_path`) only
for a serial build, so a grid build's map is unchanged.

## Verification

All MEASURED; logs and reports in `research/artifacts/v4-div/check/`. Under the user-approved shorter plan the branch runs only the
quick gates; cut4, abort safety, hb-versions, CoreText, `test_harfbuzz --exhaustive` and `test_coverage` run once on the combined
release candidate (TODO there).

On the layout build (branch head): `test_glyph_blocks --natural-dir --baseline-dir` 20 / 20; walker count and walk set (section
"The HarfBuzz digest and the glyph layout"); check4 div-long 52,066 ok per style (47877dd build); full `test_invariants` 444 / 444
with the sanitizer at 9 walks (47877dd build; 53fb99c changes only the glyph order, which `test_glyph_blocks` check 4 covers).

On the fonts of `da17dc3` (forward slide, in-lane placement) unless marked (`r2-*`):

- checker4 (`v4/check`, `--old` v3.4, one style at a time, 3 workers):
  - div-equal, 2,123,200 lines per style (exhaustive A / B for 2..3-digit B, plain and `ss02`, divide signs, wide dividends,
    contexts): identical to v3.4, 0 differ, 0 wrong, Regular and Strict.
  - div-long, 52,066 lines per style (4..20-digit divisors: edges, random, contexts, plain and `ss02`): 52,066 equal to the oracle,
    0 `alt:`, 0 none, 0 wrong, 0 outline mismatches, Regular and Strict.
  - regression, 75,675 lines per style (plain, `ss01`, `ss02`): identical to v3.4, Regular and Strict.
- `measure_sanitizer_budget.py`: 9 full walks fit, Regular and Strict (8 required).
- `test_invariants --skip-sanitizer`: 441/441 pass.
- cut4 on 5 engines (2.6.4, 3.4.0, 8.0.0, 11.0.0, 15.2.0), plain and `ss02` (first production build, Type 8 slide): Regular 227,788 cuts,
  Strict 230,266 cuts, 0 WRONG, 0 MISLEADING, 0 FALSE_MARK, pending blocks only on 15.2.
- `test_harfbuzz --exhaustive` (first production build): Regular 471,988/471,988, Strict 472,033/472,033, 0 aborts. The testlib oracle
  has the 4..20-digit display (`testlib.long_decimal_quotient`) and takes divisors of up to 20 typed digits, so the length-pair suite
  covers |B| = 1..20.

## Skip-one (one lookup refused through the message callback; no engine does this, it is a model)

MEASURED with `research/artifacts/v4-div/skip_one.py` on `1000/37=`, `22/70=`, `1/7=`, `1/1234=`, plain and `ss02`, Regular, v3.4 against
v4-div, every top-level lookup skipped in turn:

- **Same as v3.4:** skipping REVEAL leaves the sealed result as D50 pending blocks; skipping KDIV_FORM under `ss02` shows the plain
  decimal (`1000/37=27.0̅2̅7̅` instead of `27r1`; also `1/1234=0.00081037…` instead of `0r1` on the new path); D55's one-digit path
  (REMAINDER, REMFORM_JOIN, REMFORM_SPLIT) is untouched. These are v3.4 behaviours and were not changed, as instructed.
- **Better than v3.4:** v3.4's grid showed a wrong-looking result when one of KDIV_COPY, KDIV_EXPAND, KDIV_FILL_B, KDIV_CASCADE, KDIV_FREAD,
  KDIV_RREAD or one KDIV_EQ pass was skipped (`1000/37=0`, `27`, `27.0̅2̅7̅0̅2̅7̅`). With the serial path, skipping any of the 280 serial passes
  shows no result (the token never reaches its final value, so SEAL seals nothing).

## GDEF changes

Against v4-merge80 (MEASURED on the Regular fonts, internal names through `build/*.glyphids.json`):

- **Glyph classes of existing glyphs:** 40 change, all of them division-grid glyphs that only the long division writes:
  the fraction-digit states `kdfd{0..9}{B,C,H,P}` go from base (1) to ligature (2), so the comparison passes skip them. No front-end,
  + - x or D55 glyph changes class.
- **New glyphs:** 3,906 (3,812 base, 45 ligature, 49 mark): the B digits, raw / loaded cells, zero slots, quotient and fraction slots
  and the two blank result positions are ligatures; holders, comparison cells, point, marker and `r` positions are marks.
- **Mark filtering sets:** the grid's two sets (`kdnull`; the 72-glyph comparison set) are gone with the grid; 10 new sets: one per
  snapshot phase 0..8 (its 5 holders `kshd2_j_*`, `kshd3_j_*`, KS_SNAP{j}) and one 42-glyph comparison set (`kdDev*`, the remainder
  cells, summaries), used by KS_EQ / KS_DECIDE / KS_STATUS.
- **Lookup flags:** the serial passes use IgnoreMarks, IgnoreMarks + IgnoreLigatures or a mark filtering set
  (`test_invariants` SERIAL_LOOKUP_FLAGS); no existing lookup's flag changes.

## Tests changed (no check weakened)

- `testlib.py`: `load_display_map` reads `div_path`; a serial map gives K = 20 and sets `constants.KDIV_PATH_STATE`; the oracle form
  `DIVISION_FORM_LONG` for 4..20 typed digits.
- `test_invariants.py`: serial pass types and flags, serial mark filtering sets (`check_serial_views`), the serial GDEF name patterns, the
  serial long-read range limits (measured), the digest check (`check_serial_digest`), and the font / map agreement on the path (0d).
- `test_coretext.py`: the growth check takes the HarfBuzz peak too (the serial machine deletes glyphs, so the final count is no longer
  the peak) and adds the shortest 4- and 20-digit divisions.
- `test_coverage.py`, `coverage_unreachable.py`, new `coverage_serial.py`: the serial path's coverage model. Regular run on the
  first production fonts (`--jobs 1`, 2,334 s): 170,484 lines, 0 wrong, 0 aborted; it failed only on 16 unobserved CONFIRM mappings,
  kdEqT5..19 -> `=` (a reverted operator) and kdEqT17 -> kdEq0 (an all-zero 17-digit divisor): reachable, but the corpus had no such
  line for those widths. `coverage_serial.confirm_lines` adds, for every width 2..20, `1.5/77..7=` (the decimal dividend reverts the
  operator) and `5/00..0=` (E). Checked cheaply with test_coverage's own observer on those 38 lines only
  (`research/artifacts/v4-div/check/confirm_cover.py`): all 16 observed in Regular and Strict, 0 wrong, 0 aborted, and the ss02
  remainder-form pass 0 wrong. The full Regular and Strict runs: TODO on the combined release candidate.
