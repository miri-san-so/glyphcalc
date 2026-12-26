# Handoff: GlyphCalc → final version

You are picking up a PhD-level research project: an OpenType font that does arithmetic during text
shaping. When you type `129+871=`, the font draws `1000`, using only GSUB substitutions: no JavaScript,
no apps. v1.0, v2.0, v2.1, v3.0, v3.1, v3.2 and v3.3 are tagged and verified (v3.0 on 2026-12-24, D61; v3.1 on 2026-12-24, D62; v3.2 on 2026-12-24, D63; v3.3 on 2026-12-25, D64); v3.4 (faster long multiplication, D65) has release date 2026-12-25 and its tag `v3.4` is set at release. **v4.0 is released** (D66 to D68: 80 subtables freed, the `×` running-total register, serial long division by 2 to 20 digits, the shared glyph-ID layout; `docs/releases/v4.0.md`, `docs/versions/v4.md`; released 2026-12-26, tag `v4.0`; its unknown figures are `{{TODO}}` placeholders). The next work is the Windows
(DirectWrite) checks and the thesis-quality write-up.

**Read in this order (about 30 minutes):**
1. `MORNING.md`: what works today, how to test it in 2 minutes, and the known limits.
2. `PLAN.md`: the design in simple English with ASCII diagrams (§3 abacus trick, §5 roadmap, §6 host rules).
3. `research/DECISION-LOG.md`: **every** decision (D1–D68) and every red-team objection, with its defense
   and verdict. Before you change anything, check that it doesn't contradict an entry here.
4. `glyphcalc/README.md`: build, test, file layout, results table, limitations.

---

## 1. Where things stand (2026-12-24)

**v4.0 (released 2026-12-26, tag `v4.0`; D66, D67, D68; Version 4.000).** Built on v3.4. Release notes: `docs/releases/v4.0.md`; design: `docs/versions/v4.md`; evidence: `research/v4-merge80.md`, `research/v4-mul-register.md`, `research/v4-glyph-blocks.md`, `research/v4-div-serial.md`, `research/v4-infra.md`. What it holds:
- **D66, v4-merge80:** 80 subtables freed (56 nested single helpers and 24 one-position Type 8 unions); same output (480,000 shapings, 0 differences from v3.4). Regular 2,001 → 1,921 subtables.
- **D67, the `×` register:** one row of 41 cells with a running total instead of a grid of |B| rows. 20 × 20 about 4.5 times faster (1,153.5 → 257.5 µs in the final bench; the rival Abacus 510.0 µs) (MEASURED). `--mul-grid {register,ripple,csa}`.
- **Shared glyph-ID layout (`glyph_blocks.py`):** gives each lane its own HarfBuzz digest residues, so lookups of other lanes are skipped on lines that do not need them. `--glyph-layout {blocks,natural}`.
- **D68, serial long division:** divisors of 2 to 20 digits; long divisors show 8 fraction digits plus a cut marker; `ss02` shows `q r rem`; 1- to 3-digit divisors give v3.4's output. On HarfBuzz 2.6.4 a short line with a long divisor uses up to 99.41% of the op budget (`8/0000000000009=`); no tested line crossed 100%, and one that did would show nothing (fail-closed); accepted by the user. v4.1: raise that margin. `--div-path {serial,grid}`. Edge-case decisions: `research/v4-div-serial.md`.
- **Test infrastructure:** `test_coverage` 4.3 times faster, `run_parallel.py` memory guard fixed, independent checkers in `research/artifacts/v4/check`.
- **v4.0 verification:** done. Full suite PASS, Safari 103 / 103 on the shipped fonts, RT12 SHIP on correctness, coverage PASS in both styles, sanitizer 7 walks (accepted). The op-share figures from RT12's addendum are in `docs/releases/v4.0.md`. Released 2026-12-26 (tag `v4.0`, main c394af7); thesis, explainer and installed fonts updated after the tag.


**v3.0 is released (tag `v3.0`, 2026-12-24, Version 3.000; merged into `main`; the user reviewed and approved it).** The tested engine is the RC at `8f0acb4`; the release adds font metadata and the OFL 1.1 license (D61). **v3.1 is released (tag `v3.1`, 2026-12-24, Version 3.100; D62):** division by a three-digit divisor (grid trims and GSUB compaction; 4 digits are out of reach within 64x), unique short post glyph names (`uXXXX.<n>`, with a glyph-ID map; shared names were rejected by RT8-N), Regular WOFF2 59,720 B (+1,128 B against v3.0). Costs: grid divisions about 35% slower, 14.2.1 worst op share 28.9%, fewer long divisions per line on HarfBuzz 2.x. Release notes: `docs/releases/v3.1.md`. **v3.2 is released (tag `v3.2`, 2026-12-24, Version 3.200; D63):** the division subtables are ordered by measured frequency, so `1000/37=` runs 845 → 495 µs (faster than v3.0); output, glyphs, subtables and GSUB are identical to v3.1; Regular WOFF2 59,832 B (+112). The divisor-sized grid was investigated and not built (a separate K = 2 grid needs 2,422 subtables, over 2,048). The tests' scratch path is fixed (`testlib.scratch_dir`). Release notes: `docs/releases/v3.2.md`. **v3.3 is released (tag `v3.3`, 2026-12-24, Version 3.300; D64): two division speed extras with identical output, a null-slot pre-pass (KDIV_NULLS before KDIV_COPY) and a K = 2 dummy column; combined speed `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag); Regular WOFF2 60,768 B; release notes `docs/releases/v3.3.md`.** **v3.4 has release date 2026-12-25 (Version 3.400; D65): faster long multiplication with identical output. Each `×` grid cell takes its carry from its right neighbour in the same row, so MUL_CARRY is removed (`×` is four lookups) and the 110 MUL_CSA rules (`full:c{C}:d{D}` and `row0:c{C}`) are ordered by measured frequency; no new glyphs (3,970), 2,001 subtables, Regular WOFF2 60,192 B (−576 B); `--mul-grid csa` rebuilds v3.3 byte for byte. Speed (MEASURED against the v3.3 tag): `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag, research/artifacts/v3.4/speed-v34.json). Checks: independent checker 8,451,518 lines, 0 visible differences from v3.3, 0 wrong products (MEASURED); full suite ALL GREEN (MEASURED), all 22 steps, real Safari included: 12 steps passed in one parallel run with `--skip-coverage`; its scheduler then ran one step at a time (the memory guard measures free RAM once, at the start, while the two coverage processes were running), so it was stopped and the other 9 steps ran on their own on the same commit (research/artifacts/v3.4/step-*.log); coverage ran as two separate processes, one per style; red team RT11 SHIP (MEASURED): 228,520 operand lines and 160,000 mixed lines with 0 differences from v3.3 and 0 wrong products; 163,258 forced cuts on HarfBuzz 2.6.4 to 15.2.0 with 0 WRONG; worst 14.2.1 op share 36.62%; CoreText passes in both styles (research/artifacts/rt11/report.md); release notes `docs/releases/v3.4.md`.** Next: the Windows DirectWrite check; optional: deduplication of the thesis chapters 5/6 passages.
v3.0 is v2.1 plus: tiered rods for + and − (D56), the `=?` mark (D57), division by a two-digit divisor with the exact
decimal or 8 cut digits and `…` (D58, K = 2), the keycap and VS16 fix, formal verification of + / − (D59) and
`run_all.sh --parallel`. Release notes: `docs/releases/v3.0.md`; design: `docs/versions/v3.md` section 0; red teams RT6-A,
RT6-B and RT7 are D60.
- **Fonts (Regular):** 4,005 glyphs, 163 lookups (54 top-level), GSUB 303,168 B, TTF 492,356 B, WOFF2 58,592 B (Strict
  WOFF2 58,912 B, LCD 58,888 B).
- **Tests (orchestrator, `run_all.sh --no-safari --parallel`, ALL GREEN, 0 SKIPPED):** invariants 390 / 390; HarfBuzz 471,949
  (Regular) and 471,994 (Strict) cases, 0 aborts; CoreText 3,580 per style, worst growth 59.6x; 24 engine sweeps, 378,122
  cuts, 0 WRONG / MISLEADING / FALSE_MARK; coverage 20,237 / 20,237; browsers Chrome 114, Firefox 112, WebKit 103; proof at n = 3
  PROVEN. The final RC run with real Safari (`research/artifacts/v3/rc/run_all-parallel-safari-final.log`) is ALL GREEN, 0 SKIPPED; DirectWrite not run. Release fonts: invariants 393/393, HarfBuzz 148,457/148,457, CoreText 3,580/3,580.
- **Decided for the release (D61):** drawing D for `=?`; dates such as `12/25=` compute (`0.48`, B3 closed); `2+2=X 5` stays a documented limit; license OFL 1.1 (miri-san-so). Nothing is open before v3.1.
- **Watch:** the sanitizer margin on HarfBuzz 2.6.4 is tight (2,042 of 2,048 subtables for 8 full walks). Another grid or
  tier lookup needs a plan first.
- The bullets below were written for v2.0 and v2.1; where they give v2 figures (glyph counts, test counts, growth 48.25x),
  the v3.0 figures above replace them. The invariants of section 2 still hold, with the tier and grid changes in D56 and D58.


- **Repo:** https://github.com/miri-san-so/glyphcalc (private, branch `main`; tags `v1.0`, `v2.0`, `v2.1`, `v3.0`).
  - Use the `miri-san-so` gh account.
  - Commit at every checkpoint; push after each.
  - Per-version documents: `docs/versions/v1.md` (tag `v1.0`), `docs/versions/v2.md`, `docs/versions/v3.md`
    (research plan, nothing built); `docs/CHANGELOG.md` has what changed between them.
- **Fonts:** `glyphcalc/fonts/GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}`. At v2.1 (D55, Version 2.100): 3,166 glyphs, 137 lookups
  (28 top-level: 23 under `rlig`, and the display lookups BEADS under `ss01`, REMFORM_JOIN and REMFORM_SPLIT under `ss02`, CAPS_LOWER under `smcp`/`pcap`, CAPS_UPPER under `c2sc`/`c2pc`),
  Regular GSUB 170,848 B, Regular WOFF2 36,240 B (`glyphcalc/build/*.stats.json`; D53 says "24 top-level", the stats file says 28 now). v2.0 (D54) was 3,109 glyphs, 135 lookups, WOFF2 35,416 B.
  - **Regular:** loose syntax, the default the user chose.
  - **Strict:** needs `=` or a space before the first number; a `=` directly after a digit is not a start marker (D50); never computes in a right-to-left-script run (D41).
  - **LCD:** COLRv0 digits drawn over a faint ghost 8.
  - The copies installed in `~/Library/Fonts` are the v1 builds from before; reinstall to test v2.
- **What v2 does today:**
  - `+` and `−` with up to **160 digits before the point and 8 after**, a signed first operand, and chains of 2 to 4 operands left to right (`1.5+2.25-0.75=3.00`; D36, D52, D53). Dates and phone numbers (`2024-12-23=`) stay inert; `10-2-3=` needs `−`.
  - `×` of A by B, each 1 to 20 digits (D43; `512*512=262144`). `÷` by one digit, A up to 20 digits, as in v1. `×` and `÷` take no decimals, sign or chain.
  - `ss01` draws results as soroban rods (D39). Space guards look through runs of any length (D40). Work per expression grows with its digits, not with the frame width (D38).
  - **The promise (D51):** an expression shows its correct result, nothing, or pending blocks (▮), possibly followed by the true last digits of its result; never a number that isn't its result. Blocks appear only on HarfBuzz 15.2 and newer.
  - RT4 fixes (D49 to D51): PDF text layer via post names, display-only small caps, vertical metrics, misread fixes (look-alike glyphs, spaces after operators, `≠`, written answers), pending blocks.
- **Verification (sub-agent's `run_all.sh` run on `3fe6d8a` + syntax, ALL GREEN per D53 after the control fix in `97d7099`; figures from D53 and `glyphcalc/tests/reports/`):**
  - Invariants 288/288. HarfBuzz: 290,447 (Regular) and 290,476 (Strict) cases, 0 aborts. CoreText: 3,163 cases per style, 3,154 glyph streams identical to HarfBuzz.
  - Forced-abort sweep (uharfbuzz 15.0): 0 wrong (4,150 and 4,102 aborted shapings); the v1 control is UNSAFE (790 wrong). Abort sweep on real HarfBuzz 2.6.4 to 15.2.0: 12 sweeps, 0 wrong; blocks on 15.2.0 only; the pre-D50 control shows 5,948 wrong.
  - HarfBuzz version matrix (6 builds, 2.6.4 to 15.2.0): PASS 12/12; worst sanitizer 8.12% on 2.6.4.
  - Outline decoder 15,586 / 15,615; coverage 13,611/13,611 reachable (3,085 proven unreachable); pyftsubset and hb-subset copies 209 each.
  - Browsers: Chrome 97/97, Firefox 95/95, WebKit 86/86. PDF text: Regular 26/26, Strict 17/17 on Chrome, WebKit and Firefox. Chrome live typing: 0 failures. Real Safari 17.6: 86/86.
  - **The orchestrator's full re-run on merged main `5d98de4`** (`sh tests/run_all.sh`, real Safari included) was ALL GREEN in 2,415 s; the abort-engines step ran. A new `run_all.sh` overwrites the reports.
  - Speed (D53, HarfBuzz 15): `1+1=` 208 µs, `12+30=` 238 µs, 160 + 160 digits 9.0 ms; 20 × 20 digit product 4.4 ms (report). CoreText growth 48.25× (cap 128×).
- **Red team:** RT1, RT2, RT3 are answered in the DECISION-LOG. RT4 (final round 1, three attackers, D48) is done: fixes in D49 to D51, syntax in D52/D53. **RT5, the second round on the fixed build (engines and syntax), is done: its misread fixes are D54 (done; orchestrator verification on merged main `5d98de4` ALL GREEN).**
- **The user is testing on Windows next.** No DirectWrite results exist yet. `glyphcalc/tests/windows/` holds
  notes and a test page (it now lists decimal and chain lines). Ask the user for their screenshots, and log the results as a new D-entry.

---

## 2. Invariants: do NOT break these (each one cost a red-team round)

| Rule | Why | Log |
|---|---|---|
| Register every COMPUTING lookup under `rlig` ONLY. The display features (`ss01`: BEADS; `ss02`: REMFORM_JOIN and REMFORM_SPLIT, which run before SEAL and only on hidden glyphs (D55, D55a); `smcp`/`pcap`: CAPS_LOWER; `c2sc`/`c2pc`: CAPS_UPPER) hold only their own display lookups, from the `constants.DISPLAY_FEATURES` allow-list, disjoint from `rlig`. Never add another display feature without extending the allow-list and the tests | calt/rclt + Arabic shaper = result printed twice (`10001000`). A display feature must not change a result, and small caps must not split a run (`0x10+1=` showed 11) | D25 (refined by D39, D49), RT2-1, RT4 C-2 |
| GLUE is the first lookup | Chrome only re-shapes the tail of edited text; without GLUE, live typing breaks | D26 |
| No `morx` table, ever | It disables GSUB in CoreText and HarfBuzz | D16 |
| No COLR in Regular/Strict | Forced-colours mode in Chrome drops COLR fonts; results are underlined instead | D27 |
| Every font is abort-exact or fail-closed, never unsafe | HarfBuzz aborts silently mid-pipeline; SEAL (last forward pass) + REVEAL (Type 8) guarantee a blank, not a wrong number | D32, D33 |
| Internal glyphs have zero advance, horizontally and vertically, **except the explicit allow-list of 30 pending-block glyphs** (`hs0`..`hs9`, `hsMinus`, `hsRem`, `hsErr`, `hsPoint`, `hsBar1`..`hsBar8`, `hsDivPt1`..`hsDivPt8`; asserted in `test_invariants`). Vertical advance is 1 em if and only if the horizontal advance is above 0 (vhea/vmtx). Pending glyphs export with U+0020 names | Zero advance is what makes an abort show nothing. The pending blocks are the only visible internal glyphs, and only when HarfBuzz 15.2 or newer stops part-way | D33, D49, D51, D53 |
| **The abort test must run per engine version, including HarfBuzz 15.2 or newer** (`tests/test_abort_engines.py`: aborts at every op in SEAL and REVEAL, sampled elsewhere; the pre-D50 control must show WRONG on 15.2). `test_abort_safety` alone (uharfbuzz 15.0) cannot see 15.2 semantics | HarfBuzz 15.2 stops every lookup after an abort, Type 8 included, so a cut REVEAL showed `129+871=000`. Correctness in one engine version says nothing about abort semantics in another | D48, D51 |
| Every intermediate state of a result must look non-numeric: sealed-but-unrevealed digits draw as a block (▮), a finished shaping never contains one | An atomic reveal is impossible on 15.2 (every visibility change is its own substitution) | D51 |
| Letters and digits must differ by at least one full stroke, 126 px (`tests/glyph_distinctness.py`, in the outline-decoder step). Characters the font does not compute with but that look like a digit or operator keep their own glyph (a blocker), placed in the raw-text block so wildcard ID ranges stay contiguous | `O`, `l`, `S` read as `0`, `1`, `5`; `2·3+4=` and `𝟏29+871=` computed a believable wrong sum | D50 (RT4 A4, A5, A9) |
| GDEF ligature class holds the chain operands already read (`dH*`, `ptH`, `padH`), the blank `bq` and the `×` row heads (`bx*`), and nothing else; the GDEF mark class holds only the `×` grid's blank upper cells and carry-save body cells | each FETCH pass's fixed distance (R + t + 2) needs the first; SEAL's walk over only the result digits needs `bq`; the grid's fixed read distances need the heads and marks | D36, D38, D43, D53 |
| **No ligature, and no multi-glyph Type 4, may touch visible glyphs.** A display feature that rewrites the result must run on hidden glyphs, before SEAL | From HarfBuzz 12, a Type 4 ligature cut by the op budget leaves its ligature glyph plus the leftover components (the ligature is written in place, the removal of the other components is lost): the first `ss02` design showed `…14285714285714285714r11̅4̅2̅8̅5̅7̅` (72 WRONG on 15.2.0). `test_abort_engines` sweeps plain and `ss02` | D55a |
| Nested lookup calls per expression grow with its digits, not with W | HarfBuzz 2.6.4 allows `64 × length` calls and then refuses further ones silently | D38 |
| Strict registers every RTL script tag with an empty language system | HarfBuzz 2.7 and older reverse RTL-script runs, so a backwards-typed expression would compute a false line | D41 |
| Few passes; sanitizer use < 25% on the worst formula (including HarfBuzz ≤ 2.7's 8× budget; v2 uses 8.12% on 2.6.4, `hb-versions.json`) | Otherwise the WHOLE GSUB is silently dropped | D21, D23, RT2 |
| Glyph order keeps wildcard classes in contiguous ID ranges (per-class bounds asserted by `tests/test_invariants.py`; WILD_READ ≤ 3, each chain wildcard WILD_t 2) | Glyph order alone can push a font over the sanitizer budget | RT2, D45, D53 |
| CoreText growth stays under 128× the input length (target ≤ 64×; now 48.25× for `1+1=` in Regular, 38.8× in Strict) | Past that, CoreText skips all later lookups | D29, D53 |
| The rod frame stays R = W + F + 1 = 169 (W = 160 integer digits, F = 8 fraction digits, M = 4 operands); a wider frame costs every short sum and the HarfBuzz 2.x packed-line cap (43 units) | The cost of a frame is paid on every sum | D52, D53 |
| Keep the CLOSURE lookup | Without it, hb-subset drops deep glyphs | D34 |
| Tests assert no aborts; the abort test classifies per expression (PARTIAL is allowed, WRONG is not) | An earlier "50×50 multiply works" claim was a masked abort | D32, D37 |

**Host rules for any page using the font (README "Host rules"):**
- one font file, never sliced by `unicode-range`; `font-synthesis: none` (D49 C-4)
- no spaces inside an expression
- `white-space: nowrap` (or `pre`) and `word-break: keep-all`, or an NBSP after `=` (D49 C-6)
- one text node per expression, no size, weight or font change inside it
- `unicode-bidi: isolate`
- `font-display: block`, regular weight
- no feature-whitelist subsetting
- Chrome canvas: `ctx.textRendering = "optimizeLegibility"` or `"geometricPrecision"` (D49 C-5)
- keep lines that hold expressions under 10,000 characters (D51: Firefox 32,760-character pieces, dense lines about 0.1 ms per character, CoreText 10,240 units)
- tagged PDFs and ActualText-aware readers (D49 C-1); the result is never in the text layer
- Strict for untrusted text and for hosts that split runs (Firefox NBSP and ZWSP, WebKit elements, SHY and ZWSP)
- `ss01` is display only; the abort test's burner groups use `cv01`–`cv23`

## 3. Remaining work toward the final version (suggested order)

1. **Windows/DirectWrite.** Collect the user's results (Chrome/Edge, Notepad, Word). If DirectWrite fails,
   study why. `research/02-coretext-directwrite.md` has the theory and `glyphcalc/tests/windows/` has the
   test page. Add the outcome as a D-entry, and add a row to the PLAN.md §6 table. The multiplication grid and the chain passes depend on
   `IgnoreLigatures` (and `IgnoreMarks`) on Type 8 and long backtracks, none checked there. **Open.**
2. **v2 adder.** **DONE** (D36, D38; decimals, signed first operand and chains D52/D53): rod adder on a 169-rod frame, both fonts fail-closed.
3. **v2 multiply.** **DONE** (D43): N×N multiplication at N = 20 (`research/v2-multiply.md`). On modern HarfBuzz the cost is O(q·N²); section 7 of that file lists possible fixes; v3.4 builds a different one (D65: row-ripple grid, four lookups, MUL_CARRY only in `--mul-grid csa` builds); v4.0 replaces the grid with a running-total register (D67, `research/v4-mul-register.md`).
4. **v2 syntax.** **DONE** (D52, D53): decimals, a signed first operand, chains of 2 to 4 operands. The `ss01` soroban bead display is **DONE** (D39). The demo page has no `ss01` switch yet.
5. **Fix the residuals.** **DONE:** NBSP guard (D40), Strict in RTL scripts (D41), signed answer after `=` (D42).
6. **CI.** **DONE:** the six HarfBuzz builds run inside `run_all.sh` (budget %, correctness, packed lines, Arabic), and the abort sweep on the real engines (`test_abort_engines.py`, needs `build_abort_probes.sh`). Scripts are in `glyphcalc/tests/hb_versions/`; the steps print SKIPPED if the builds are missing.
7. **RT4, final red-team round 1.** **DONE** (D48 to D51): 3 attackers on `80d0e45`; fixes for PDF text, small caps, vertical text, misreads and HarfBuzz 15.2 abort semantics; host rules documented.
8. **RT5, the second red-team round on the fixed build.** **DONE: D54** (engines and syntax; fixes merged as `5d98de4`, verified ALL GREEN by the orchestrator's full run, 2,415 s). Log every objection → defense → verdict → plan change as D-entries.
9. **Release v2.** **DONE:** the orchestrator's full `run_all.sh` re-run on merged main `5d98de4` was ALL GREEN. Release date 2026-12-23, tag `v2.0`.
10. **v2.1, exact decimal division.** **DONE** (D55, D55a; merged at `da28fda`, Version 2.100): `17/5=3.4`, repetend barred, `ss02` keeps `3r2`. The orchestrator's full `sh tests/run_all.sh` on main, real Safari included, was ALL GREEN (browsers 100/98/89 and Safari 89/89; 24 abort sweeps, 0 WRONG).
11. **v3.0.** **RELEASED** (tag `v3.0`, 2026-12-24; D56 to D61): tiered rods, `=?`, division by two digits, keycap fix, proof re-run, parallel tests, the RT7 F1 fix, the host-rules README, dates compute (B3 decided), real Safari ALL GREEN, OFL 1.1 license. **v3.1 RELEASED** (tag `v3.1`, 2026-12-24; D62): 3-digit division, unique short glyph names, red team RT8 (0 WRONG, 0 FALSE_MARK, 0 MISLEADING drawn in about 530,000 division shapings checked against Fraction; shared glyph names rejected (RT8-N)). **v3.2 RELEASED** (tag `v3.2`, 2026-12-24; D63): frequency subtable order (division about 41% faster, `1000/37=` 845 → 495 µs), the tests' scratch path fixed (`testlib.scratch_dir`), the divisor-sized grid not built. **v3.3 RELEASED** (tag `v3.3`, 2026-12-24; D64): null-slot pre-pass and K = 2 dummy column (division speed, same output). Next: the Windows DirectWrite check; optional: deduplication of the thesis chapters 5/6 passages. Still future: precedence, brackets, division by four or more digits (not reachable within 64x), the long-tier proof at W = 160, the multi-board fallback (D33) and DirectWrite.
12. **Write-up.**
   - The thesis chapters (`thesis/`): model and theorems (research/05), constructions (06, 08), engine limits
     (01–03), ethics (PLAN §8).
   - The contribution is narrowed after RT3 (PLAN §9). Do not overclaim novelty: prior art is in research/04.

---

## 4. How to work here

- **Verify, don't trust.** A builder once reported "fully green" while reading old stats. Re-run
  `run_all.sh` yourself, look at the screenshots in `glyphcalc/tests/reports/screens/`, and spot-check
  with `hb-shape`.
- **Every change gets:**
  - a DECISION-LOG entry, saying what it was before, what changed, and the evidence
  - regression tests
  - updates to README, PLAN and MORNING if anything user-facing changed.
- **The user's coding rules (global CLAUDE.md):**
  - try/except in every function
  - docstrings on every function
  - repeated strings go in `src/constants.py`
  - no single-character variable names
  - spaces, not tabs
  - never reformat files
  - always update docs.
- **Agents:** Opus orchestrates and makes the decisions; sub-agents (Opus when the user asks for it)
  do the grunt work. Run at most 10 at a time, in parallel where possible.
- **Commits:** checkpoint often, push each time, and end messages with the attribution lines the
  harness gives.
- **Tools on this Mac:**
  - fontTools 4.53 with feaLib
  - `hb-shape`/`hb-subset` 14.2.1 (brew)
  - uharfbuzz (HarfBuzz 15.0)
  - six real HarfBuzz builds, 2.6.4 to 15.2.0, and abort probes (`glyphcalc/tests/hb_versions/build_harfbuzz.sh`, `build_abort_probes.sh`); the abort sweep on real engines needs both
  - a Swift CoreText harness (`glyphcalc/tests/coretext/`)
  - headless Chrome and Firefox; Safari/WKWebView
  - ots-sanitize.

  Safari automation needs "Allow remote automation" turned on.
- **Demo server:** `cd glyphcalc && python3 -m http.server 8000` → http://localhost:8000/demo/

---

## 5. Residuals and platform limits (documented, not fixed)

| residual | status | log |
|---|---|---|
| NBSP guard looked back 8 spaces | **closed**: any run length | D40 |
| Strict on HarfBuzz ≤ 2.7 with Arabic LTR: wrong order | **closed for Strict** (never computes in RTL scripts). Regular on ≤ 2.7: a backwards-typed expression in an RTL-script run computes a false line (10 of 10 test lines on 2.6.4); documented platform limit, browsers unaffected | D41 |
| `3-5=-2` shows `3-5=-2-2` (a written answer with a sign or a point after `=`) | **fixed** | D42, generalised in D50 A3 |
| HarfBuzz 2.x output cap (32 × input length, floor 8,192) | a packed `1+1= ` grows 48.25×, so on 2.x a line of **43 or more** packed one-digit sums shows no result at all (2 of 172 packed lines per font on 2.6.4). Never wrong. Accepted; v3 tiered rods are the fix. Whether a long line computes on 2.x also depends on the buffer's earlier use | D38, D52, RT4 F5 |
| Run splits (Firefox NBSP, ZWSP and 32,760-character pieces; WebKit elements, SHY, ZWSP) | Regular can compute the part after a split (`1`, SHY, `29+871=` shows 900 in WebKit). Strict shows no result. Host rule: Strict for untrusted text; keep lines under 10,000 characters | RT1-1, D50, D51 |
| Pending blocks (▮) on HarfBuzz 15.2 and newer | by design, when an abort lands inside SEAL or REVEAL; never a wrong digit | D51 |
| Slow layout on long lines (about 0.1 ms per character; 10 s for 100,000 characters in Chrome; 2.3 s per keystroke in Firefox) and CoreText running no GSUB over 10,240 UTF-16 units | host rule (under 10,000 characters); no cheap font-side cap exists, because GSUB has no counter. Real remedies: tiered rods, a cheaper MUL_CSA | D51 (RT4 F4, F6) |
| WebKit draws this font sideways in upright vertical text | cosmetic; Chrome and Firefox fixed | D49 |
| Chrome canvas shapes word by word unless `textRendering` is set | host rule; unsupported otherwise | D49 C-5 |
| Pdfminer and pypdf ignore ActualText and show NULs for Chrome PDFs | no font can fix this; the result is never in the text layer | D49 C-1 |
| Cosmetic and low-severity RT4 items: `ss01` after an abort draws digits (F7); a trailing unfinished expression blanks the line's earlier results (F8); op-counter overflow at 524,288 and 2,097,152 characters (F9); caret placement in WebKit (C-8); `2+2=/=5` reads as 4 ≠ 5; Arabic-Indic digits in separate bidi runs | documented, never wrong | D48, D50, D51 |
| DirectWrite, Android | untested | — |
| Short sums about 7 times slower than v1 (`12+30=` 35 µs, now 238 µs); a 160 + 160 digit sum 9 ms | accepted price of the 169-rod frame and the four FETCH passes | D36, D53 |
| Coverage: 13,611 of 16,696 mappings observed, 3,085 proven unreachable, reachable coverage 100% | **closed** by the reachability analysis; the result depends on the default corpus size | D44, D53 |
| Product cost O(q·N²) on modern HarfBuzz (20 × 20 digits 4.4 ms median, 3.8 ms in Chrome layout) | v3.4 builds the cheaper MUL_CSA (row ripple, four lookups): 20 × 20 3,804 → 1,210 µs (−68%, 3.1 times faster); the figure at left is v3.2's; v4.0 (draft): the register takes 20 × 20 to about 325 µs (MEASURED, D67) | D43, D65 |
| Multiplication grid and chain passes on DirectWrite | untested (they need `IgnoreLigatures`, and `IgnoreMarks` for the grid, on Type 8, with backtracks of 42 and up to 175 glyphs) | D43, D53 |
| D53 gives 24 top-level lookups; `build/*.stats.json` gives 26 | the stats file counts the three display lookups; fix the D53 text when the re-run is recorded | D53 |
| The abort sweep at every single op over all lookups on 14.2.1 and 15.2.0 was started and not finished | `run_all` covers every op only in SEAL and REVEAL, and 24 samples elsewhere | D51 |
