# Handoff: GlyphCalc → final version

You are picking up a PhD-level research project: an OpenType font that does arithmetic during text
shaping. When you type `129+871=`, the font draws `1000`, using only GSUB substitutions: no JavaScript,
no apps. v1 is built, verified and pushed. Your job is to take it to the **final version**: the v2
features, the Windows checks and the thesis-quality write-up.

**Read in this order (about 30 minutes):**
1. `MORNING.md`: what works today, how to test it in 2 minutes, and the known limits.
2. `PLAN.md`: the design in simple English with ASCII diagrams (§3 abacus trick, §5 roadmap, §6 host rules).
3. `research/DECISION-LOG.md`: **every** decision (D1–D35) and every red-team objection, with its defense
   and verdict. Before you change anything, check that it doesn't contradict an entry here.
4. `glyphcalc/README.md`: build, test, file layout, results table, limitations.

---

## 1. Where things stand (2026-12-23)

- **Repo:** https://github.com/miri-san-so/glyphcalc (private, branch `main`, last commit `a082c34`).
  - Use the `miri-san-so` gh account.
  - Commit at every checkpoint; push after each.
- **Fonts:** `glyphcalc/fonts/GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}`.
  - **Regular:** loose syntax, the default the user chose.
  - **Strict:** needs `=` or a space before the first number.
  - **LCD:** COLRv0 digits drawn over a faint ghost 8.
  - All three are installed on this Mac in `~/Library/Fonts`. The user confirmed they work in TextEdit.
- **What v1 does:**
  - `+` and `−` up to 20 digits each.
  - `×` and `÷` by one digit; division gives `3r2`, and `÷0` gives `E`.
  - Negative results.
  - Several sums on a line, separated by spaces.
  - Full printable ASCII drawn as 14/16-segment glyphs.
- **Verification (`sh glyphcalc/tests/run_all.sh`, about 4 minutes, ALL GREEN):**
  - HarfBuzz: about 162,000 cases per font. CoreText: 1,919, with glyph streams identical to HarfBuzz.
  - Forced-abort sweep: 0 wrong answers; the run fails closed, showing a blank instead.
  - Independent outline decoder, rule coverage (91.5%; the rest is proven unreachable), canary,
    pyftsubset and hb-subset.
  - Browsers: Chrome, Firefox, WebKit and Safari.
  - Chrome live typing (CDP), with a negative control.
- **Red team (RT1, RT2, RT3):** all objections are answered in the DECISION-LOG. RT2 also re-attacked v1
  on 6 HarfBuzz versions (2.6.4 → 15.2): sanitizer use was 2–5% (≤ 7% with hostile glyph order), and
  correctness was 100%.
- **The user is testing on Windows next.** No DirectWrite results exist yet. Ask the user for their
  screenshots, and log the results as a new D-entry.

## 2. Invariants: do NOT break these (each one cost a red-team round)

| Rule | Why | Log |
|---|---|---|
| Register lookups under `rlig` ONLY | calt/rclt + Arabic shaper = result printed twice (`10001000`) | D25, RT2-1 |
| GLUE is the first lookup | Chrome only re-shapes the tail of edited text; without GLUE, live typing breaks | D26 |
| No `morx` table, ever | It disables GSUB in CoreText and HarfBuzz | D16 |
| No COLR in Regular/Strict | Forced-colours mode in Chrome drops COLR fonts; results are underlined instead | D27 |
| Every font is abort-exact or fail-closed, never unsafe | HarfBuzz aborts silently mid-pipeline; SEAL (last forward pass) + REVEAL (Type 8) guarantee a blank, not a wrong number | D32, D33 |
| Internal glyphs have zero advance | Needed for fail-closed | D33 |
| Few passes; sanitizer use < 25% on the worst formula (including HarfBuzz ≤ 2.7's 8× budget) | Otherwise the WHOLE GSUB is silently dropped | D21, D23, RT2 |
| Glyph order keeps wildcard classes in contiguous ID ranges | Glyph order alone can push a font over the sanitizer budget | RT2 |
| CoreText growth stays under 128× the input length (target ≤ 64×) | Past that, CoreText skips all later lookups | D29 |
| Keep the CLOSURE lookup | Without it, hb-subset drops deep glyphs | D34 |
| Tests assert no aborts | An earlier "50×50 multiply works" claim was a masked abort | D32 |

**Host rules for any page using the font (README §host rules):**
- no spaces inside an expression
- `white-space: nowrap` and `word-break: keep-all`
- one text node
- `unicode-bidi: isolate`
- `font-display: block`
- regular weight
- no feature-whitelist subsetting

## 3. Remaining work toward the final version (suggested order)

1. **Windows/DirectWrite.** Collect the user's results (Chrome/Edge, Notepad, Word). If DirectWrite fails,
   study why. `research/02-coretext-directwrite.md` has the theory. Add the outcome as a D-entry, and add
   a row to the PLAN.md §6 table.
2. **v2 adder.** Implement the 4-pass adder (D28, research/05: 106 glyphs, 62 rules, correct to W=32,000). Set
   the width to the CoreText cap: + and − allow N ≤ 169 (research/06, per-operator table). Keep both fonts
   fail-closed.
3. **v2 multiply.** Implement the soroban-grid N×N multiply (D30; raster-scan lemma, research/08; prototype in
   `research/artifacts/` and `research/08` prototype-abacus).
   - Keep N ≤ 16. RT2 measured N=20/30 at 25–33% sanitizer use and multi-second freezes in Chrome.
   - Measure the cost per expression.
4. **v2 syntax.** Add:
   - decimals (`1.5+2.25=`)
   - a negative first number
   - chains (`1+2+3=`, left to right)
   - the `ss01` soroban bead display.

   Each new syntax needs RT1-style misread cases, in the form "correct or no result, never wrong".
5. **Fix the residuals.**
   - (Fixed, D40) The space guards used to look back only 8 spaces; they now cover any run length.
   - Strict, on HarfBuzz ≤ 2.7, with Arabic LTR: wrong order. Consider a guard, or document it as a
     platform limit.
6. **CI.** Run RT2's 6 patched HarfBuzz builds in the test suite (budget % plus correctness). Its scripts
   are in `research/artifacts/redteam-robustness/`. The compiled binaries and the HarfBuzz sources were
   removed from the repo to save space; rebuild them with `hb/patch.py`.
7. **v3, research.** Long division (SRT grid), precedence and brackets, formal verification, and the
   multi-board fallback (D33; built, but only a 1.1–1.4× gain).
8. **Write-up.**
   - The thesis chapters: model and theorems (research/05), constructions (06, 08), engine limits
     (01–03), ethics (PLAN §8).
   - The contribution is narrowed after RT3 (PLAN §9). Do not overclaim novelty: prior art is in research/04.
9. **Red-team the final build again.** Spawn 3 attackers (platforms, robustness, research), as for v1.
   Log every objection → defense → verdict → plan change in the DECISION-LOG.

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
