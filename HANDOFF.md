# Handoff: GlyphCalc → final version

You are picking up a PhD-level research project: an OpenType font that does arithmetic during text
shaping. When you type `129+871=`, the font draws `1000`, using only GSUB substitutions: no JavaScript,
no apps. v1 is tagged and verified. v2 is partly built on `main` (see §1 and §3). Your job is to take it to the **final version**: the rest of v2, the Windows checks and the thesis-quality write-up.

**Read in this order (about 30 minutes):**
1. `MORNING.md`: what works today, how to test it in 2 minutes, and the known limits.
2. `PLAN.md`: the design in simple English with ASCII diagrams (§3 abacus trick, §5 roadmap, §6 host rules).
3. `research/DECISION-LOG.md`: **every** decision (D1–D43) and every red-team objection, with its defense
   and verdict. Before you change anything, check that it doesn't contradict an entry here.
4. `glyphcalc/README.md`: build, test, file layout, results table, limitations.

---

## 1. Where things stand (2026-12-23)

- **Repo:** https://github.com/miri-san-so/glyphcalc (private, branch `main`, last commit `80d0e45`).
  - Use the `miri-san-so` gh account.
  - Commit at every checkpoint; push after each.
  - Per-version documents: `docs/versions/v1.md` (tag `v1.0`), `docs/versions/v2.md`, `docs/versions/v3.md`
    (research plan, nothing built); `docs/CHANGELOG.md` has what changed between them.
- **Fonts:** `glyphcalc/fonts/GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}`. At `80d0e45` (D43): 2,239 glyphs, 97 lookups
  (20 top-level: 19 under `rlig`, BEADS under `ss01`), Regular GSUB 127,548 B, Regular WOFF2 20,776 B
  (`glyphcalc/build/*.stats.json`).
  - **Regular:** loose syntax, the default the user chose.
  - **Strict:** needs `=` or a space before the first number; never computes in a right-to-left-script run (D41).
  - **LCD:** COLRv0 digits drawn over a faint ghost 8.
  - The copies installed in `~/Library/Fonts` are the v1 builds from before; reinstall to test v2.
  - D42 (a signed or decimal number after `=` guards the `=`) and D43 (N×N multiplication) are on `main`;
    the sizes in this file are the D43 build's.
- **What v2 does today:**
  - `+` and `−` up to **169 digits** each (rod adder, D36); several sums per line.
  - `×` of A by B, each 1 to 20 digits (D43; `512*512=262144`, 20 nines × 20 nines gives all 40 digits).
  - `÷` by one digit, A up to 20 digits, as in v1.
  - `ss01` draws results as soroban rods (D39).
  - Space guards look through runs of any length (D40).
  - Work per expression grows with its digits, not with the width (D38).
- **Verification (`sh glyphcalc/tests/run_all.sh --no-safari`, ALL GREEN per D43; figures from D43 and `glyphcalc/tests/reports/`):**
  - HarfBuzz: 267,574 (Regular) and 267,618 (Strict) cases, 0 aborts; the exhaustive suite includes every
    3-digit × 2-digit pair. CoreText: 2,402 cases per style, 2,311 glyph streams identical to HarfBuzz.
  - Forced-abort sweep: 0 wrong of 15,626 per font; the v1 control is still UNSAFE (790 wrong).
  - HarfBuzz version matrix (6 builds, 2.6.4 to 15.2.0): PASS 12/12, packed lines correct on all (132 per run).
  - Outline decoder, coverage (85.7% of mappings observed, 0 wrong), pyftsubset and hb-subset copies.
  - Browsers: Chrome 56/56, Firefox 55/55 + 1 known, WebKit 51/51 + 3 known. Chrome live typing: 0 failures.
    Safari itself is not in the current report.
  - Budgets (D43): sanitizer 6.38% worst (HarfBuzz 2.6.4); 2.6.4 nested calls `512*512=` 12.3%, 20 × 20 6.1%,
    worst line in the font `÷` `17/5=` 23.1%; HarfBuzz 14.2.1 peak 42.2%.
- **Red team (RT1, RT2, RT3):** all objections are answered in the DECISION-LOG. RT2's six-version idea is now
  a CI step (`tests/test_hb_versions.py`).
- **The user is testing on Windows next.** No DirectWrite results exist yet. `glyphcalc/tests/windows/` holds
  notes and a test page. Ask the user for their screenshots, and log the results as a new D-entry.

---

## 2. Invariants: do NOT break these (each one cost a red-team round)

| Rule | Why | Log |
|---|---|---|
| Register every COMPUTING lookup under `rlig` ONLY. `ss01` may hold display lookups only (BEADS, `constants.DISPLAY_LOOKUPS`) | calt/rclt + Arabic shaper = result printed twice (`10001000`). A display feature must not change a result | D25 (refined by D39), RT2-1 |
| GLUE is the first lookup | Chrome only re-shapes the tail of edited text; without GLUE, live typing breaks | D26 |
| No `morx` table, ever | It disables GSUB in CoreText and HarfBuzz | D16 |
| No COLR in Regular/Strict | Forced-colours mode in Chrome drops COLR fonts; results are underlined instead | D27 |
| Every font is abort-exact or fail-closed, never unsafe | HarfBuzz aborts silently mid-pipeline; SEAL (last forward pass) + REVEAL (Type 8) guarantee a blank, not a wrong number | D32, D33 |
| Internal glyphs have zero advance | Needed for fail-closed | D33 |
| GDEF ligature class holds the confirmed B digits (`baV`, `bsV`), the blank `bq` and the `×` row heads (`bx*`), and nothing else; the GDEF mark class holds only the `×` grid's blank upper cells and carry-save body cells | FETCH_A's fixed distance W+3 needs the first; SEAL's walk over only the result digits needs the second; the grid's fixed read distances need the heads and marks | D36, D38, D43 |
| Nested lookup calls per expression grow with its digits, not with W | HarfBuzz 2.6.4 allows `64 × length` calls and then refuses further ones silently | D38 |
| Strict registers every RTL script tag with an empty language system | HarfBuzz 2.7 and older reverse RTL-script runs, so a backwards-typed expression would compute a false line | D41 |
| Few passes; sanitizer use < 25% on the worst formula (including HarfBuzz ≤ 2.7's 8× budget; v2 uses 6.38% on 2.6.4, `hb-versions.json`) | Otherwise the WHOLE GSUB is silently dropped | D21, D23, RT2 |
| Glyph order keeps wildcard classes in contiguous ID ranges (per-class bounds asserted by `tests/test_invariants.py`; WILD_READ ≤ 3) | Glyph order alone can push a font over the sanitizer budget | RT2, D45 |
| CoreText growth stays under 128× the input length (target ≤ 64×) | Past that, CoreText skips all later lookups | D29 |
| Keep the CLOSURE lookup | Without it, hb-subset drops deep glyphs | D34 |
| Tests assert no aborts; the abort test classifies per expression (PARTIAL is allowed, WRONG is not) | An earlier "50×50 multiply works" claim was a masked abort | D32, D37 |

**Host rules for any page using the font (README §host rules):**
- no spaces inside an expression
- `ss01` is display only; the abort test's burner groups use `cv01`–`cv13`
- `white-space: nowrap` and `word-break: keep-all`
- one text node
- `unicode-bidi: isolate`
- `font-display: block`
- regular weight
- no feature-whitelist subsetting

## 3. Remaining work toward the final version (suggested order)

1. **Windows/DirectWrite.** Collect the user's results (Chrome/Edge, Notepad, Word). If DirectWrite fails,
   study why. `research/02-coretext-directwrite.md` has the theory and `glyphcalc/tests/windows/` has the
   test page. Add the outcome as a D-entry, and add a row to the PLAN.md §6 table. **Open.**
2. **v2 adder.** **DONE** (D36): rod adder, W = 169, both fonts fail-closed. Cost per expression fixed in
   D38. Remaining idea: a cheaper FETCH_B / FETCH_A (O(W²) per expression on modern HarfBuzz, D38).
3. **v2 multiply.** **DONE** (D43): N×N multiplication at N = 20, a grid of five Type 8 lookups
   (`research/v2-multiply.md`), merged and re-verified on `main`. Remaining: DirectWrite is untested (the Windows
   kit includes `512*512=` and 20 × 20); on modern HarfBuzz the cost is O(q·N²), and a cheaper MUL_CSA is
   described in `research/v2-multiply.md` section 7 (not built).
4. **v2 syntax.** **IN PROGRESS (being integrated):**
   - decimals (`1.5+2.25=`)
   - a negative first number
   - chains (`1+2+3=`, left to right)

   Each new syntax needs RT1-style misread cases, in the form "correct or no result, never wrong".
   The `ss01` soroban bead display is **DONE** (D39). The demo page has no `ss01` switch yet.
5. **Fix the residuals.** **DONE:**
   - the NBSP guard (D40: any length)
   - Strict with Arabic LTR on HarfBuzz ≤ 2.7 (D41: Strict off in RTL scripts; Regular documented)
6. **CI.** **DONE:** the six HarfBuzz builds run inside `run_all.sh` (budget %, correctness, packed lines,
   Arabic). Scripts are in `glyphcalc/tests/hb_versions/`; the builds are created by `build_harfbuzz.sh`
   and the step prints SKIPPED if they are missing.
7. **v3, research.** Not built. See `docs/versions/v3.md`: long division (SRT grid), precedence and
   brackets, formal verification, and the multi-board fallback (D33; built, but only a 1.1–1.4x gain).
8. **Write-up.**
   - The thesis chapters (`thesis/`): model and theorems (research/05), constructions (06, 08), engine limits
     (01–03), ethics (PLAN §8).
   - The contribution is narrowed after RT3 (PLAN §9). Do not overclaim novelty: prior art is in research/04.
9. **Red-team the final build again.** Spawn 3 attackers (platforms, robustness, research), as for v1.
   Log every objection → defense → verdict → plan change in the DECISION-LOG.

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
| `3-5=-2` shows `3-5=-2-2` (a written answer with a sign or a point after `=`) | **fixed** (found by the syntax study) | D42 |
| HarfBuzz 2.x output cap (32 × input length, floor 8,192) | a line of many one-digit sums can show no result at all. Measured on 2.6.4 with `1+1= ` repeated: 48 to 51 and 71 to 77 copies fail, 44 to 47 and 52 to 70 work. D38 says "about 48 or more"; the pattern is not monotonic. Never wrong | D38 |
| Run splits (Firefox NBSP, WebKit per-element shaping) | unchanged since v1; Strict shows no result instead of a wrong one | RT1-1 |
| DirectWrite, Android | untested | — |
| Short sums about 2x slower than v1 | accepted price of W = 169 | D36 |
| Coverage 85.7% (v1: 91.5%; 86.7% before D43); MUL_CSA 4,335 of 5,700 observed | the unobserved mappings have not been shown unreachable; a reachability analysis is in progress | — |
| Product cost O(q·N²) on modern HarfBuzz (20 × 20 digits about 4.6 ms median, 3.8 ms in Chrome layout) | accepted; a cheaper MUL_CSA is described, not built | D43 |
| Multiplication grid on DirectWrite | untested (needs `IgnoreLigatures IgnoreMarks` on Type 8 and a 42-glyph backtrack) | D43 |

