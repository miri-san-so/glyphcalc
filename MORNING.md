# Good morning: GlyphCalc status

## 2-minute test

```sh
cd ~/Desktop/apps/font-calculator/glyphcalc
python3 -m http.server 8000      # then open http://localhost:8000/demo/
```

Type `129+871=` in the box. The font draws `1000`, underlined. No JavaScript does the math. Try `1.5+2.25-0.75=` (gives `3.00`) and `-3+5=` too.
Click any example card to try it. Radio buttons switch between the three fonts.
(The README says double-clicking `demo/index.html` also works. If the digits look plain, use the
server above: some browsers block fonts loaded from a parent folder over `file://`.)

To use it anywhere on the Mac, double-click `glyphcalc/fonts/GlyphCalc-Regular.ttf` → *Install Font*.
Then try it in TextEdit or Pages, set in GlyphCalc. Keep each expression on one line, with no spaces inside it. Several on a line, separated by spaces, all compute.
To see the soroban-rod display, turn on the stylistic set `ss01` (CSS `font-feature-settings: "ss01"`; the demo page has no switch for it yet). The stylistic set `ss02` shows division as quotient and remainder (`17÷5=3r2`).

## v4.0 (release date 2026-12-26; tag `v4.0` is set at release)

v4.0 is the release candidate (D66 to D68, `docs/releases/v4.0.md`, `docs/versions/v4.md`). What is in it: 80 subtables freed (same output); a running-total register for `×`, about 4.5 times faster on 20 × 20 (1,153.5 → 257.5 µs, MEASURED in the final bench; the rival Abacus 510.0 µs, so 2.0 times faster than the rival); a shared glyph-ID layout so HarfBuzz skips lookups a line does not need; serial long division by divisors of 2 to 20 digits (long divisors show 8 fraction digits plus a cut marker, `ss02` shows `q r rem`, 1- to 3-digit divisors give the same output as v3.4); `test_coverage` 4.3 times faster and a fixed `run_parallel.py` memory guard. Final figures are in the release notes: the rival Abacus is beaten on 20 × 20 `×` (257.5 against 510.0 µs); the shipped WOFF2 is 66,424 B Regular. RT12: SHIP on correctness; coverage PASS in both styles; the full suite passed except Safari, which is pending with you. Windows is not tested. Next: the Windows DirectWrite check.

## v3.4 (release date 2026-12-25, tag `v3.4`)

v3.4 is the release candidate for faster long multiplication (D65, `docs/releases/v3.4.md`). The font draws the same results as v3.3. Each cell of the `×` grid takes its carry from its right neighbour in the same row, so a cell is final after MUL_CSA and MUL_CARRY is removed (`×` is four lookups); the 110 MUL_CSA rules are ordered by measured frequency. Speed (MEASURED against the v3.3 tag, uharfbuzz): `7×5=` 290 → 119 µs (−59%), `7391×5026=` 433 → 190 µs (−56%), `739184620×502648193=` 1,004 → 388 µs (−61%), `73918462057391846205×5=` 348 → 187 µs (−46%), `5×73918462057391846205=` 485 → 309 µs (−36%), `125125*12512521=` 616 → 259 µs (−58%); `129+871=` (67 → 66 µs) and `1000/37=` (443 → 447 µs) did not move (MEASURED, uharfbuzz, Regular, median of 301 interleaved runs against the v3.3 tag, research/artifacts/v3.4/speed-v34.json). 20 × 20: 3,804 → 1,210 µs (−68%, 3.1 times faster); `512*512=`: 341 → 154 µs (−55%). Output check against v3.3 (independent checker, MEASURED): 8,451,518 lines, 0 visible differences, 0 wrong products. Full suite ALL GREEN (MEASURED), all 22 steps, real Safari included: 12 steps passed in one parallel run with `--skip-coverage`; its scheduler then ran one step at a time (the memory guard measures free RAM once, at the start, while the two coverage processes were running), so it was stopped and the other 9 steps ran on their own on the same commit (research/artifacts/v3.4/step-*.log); coverage ran as two separate processes, one per style; red team RT11 SHIP (MEASURED): 228,520 operand lines and 160,000 mixed lines with 0 differences from v3.3 and 0 wrong products; 163,258 forced cuts on HarfBuzz 2.6.4 to 15.2.0 with 0 WRONG; worst 14.2.1 op share 36.62%; CoreText passes in both styles (research/artifacts/rt11/report.md). No new glyphs: 3,970 (the 200 `xc_*` glyphs are not made), subtables 2,001 (limit 2,048), Regular WOFF2 60,192 B (−576 B against v3.3). `build_font.py --mul-grid csa` rebuilds v3.3's grid byte for byte. Windows is not tested. Next: the Windows DirectWrite check; the next `×` costs are MUL_FILL_A and MUL_READ; optional: deduplication of the thesis chapters 5/6 passages.

## v3.3 released (tag `v3.3`, 2026-12-25)

v3.3 is released (D64, `docs/releases/v3.3.md`). The font draws the same results as v3.2, with two division speed extras. A null-slot pre-pass (KDIV_NULLS) nulls the unused grid slots in one walk each before KDIV_COPY: MEASURED alone, `1000/37=` 518 → 490 µs. A K = 2 dummy column lets a 1- or 2-digit divisor run with 4 of 5 CASCADE columns: MEASURED alone, 482 → 459 µs. Combined speed: `1000/37=` 496 → 443 µs (−10.6%), `1/97=` 491 → 442 µs (−10.1%), `17/50=` 348 → 306 µs (−12.0%), `1000/123=` 469 → 447 µs (−4.8%), `999/999=` 559 → 534 µs (−4.4%); `12345678901234567890/999=`, `129+871=` and `512*512=` unchanged within ±0.5% (MEASURED, uharfbuzz, median of 301 interleaved runs against the v3.2 tag). Regular WOFF2 is 60,768 B; subtables 2,013 (limit 2,048). Windows is not tested. Next: the Windows DirectWrite check; optional: deduplication of the thesis chapters 5/6 passages.

## v3.2 released (tag `v3.2`, 2026-12-24)

v3.2 is released (D63, `docs/releases/v3.2.md`). The font draws the same results as v3.1, but division is faster: the division subtables are ordered by how often they match. `1000/37=` takes 495 µs instead of 845 µs (about 41% faster, and faster than v3.0's 620 to 640 µs); `129+871=` is unchanged. Regular WOFF2 is 59,832 B (+112 B against v3.1). The divisor-sized grid was investigated and not built: a separate grid needs 2,422 subtables, over the 2,048 limit. The tests no longer hard-code an old scratch folder. Windows is not tested. Next: the Windows DirectWrite check and the thesis write-up; optional: the COPY null-slot cost (+22 µs) and a "shared" K = 2 dummy column (3 to 4%).

## v3.1 released (tag `v3.1`, 2026-12-24)

v3.1 is released (D62, `docs/releases/v3.1.md`): `÷` by a **three-digit** number (`1000/123=` shows `8.13008` with the repeating digits barred; four digits show nothing), with unique short glyph names (`uXXXX.<n>`). The font is slightly larger than v3.0 (Regular WOFF2 59,720 B, +1,128 B). Shared names would have been 4 KB smaller, but PostScript output drew wrong results and Apple FontValidator rejected them (RT8-N), so they are not used. The cost (recovered in v3.2): every grid division was about 35% slower (`1000/37=` 0.82 → 1.10 ms) and fewer long divisions fit on one line on HarfBuzz 2.x (blank, never wrong). Red team RT8: 0 WRONG, 0 FALSE_MARK, 0 MISLEADING drawn in about 530,000 division shapings checked against Fraction; shared glyph names rejected (RT8-N). Windows is not tested.

## v3.0 released (tag `v3.0`, 2026-12-24)

v3.0 is released: you reviewed it, installed it and approved it. It is licensed under the SIL Open Font License 1.1 (copyright 2026 miri-san-so; `OFL.txt`). Release notes: `docs/releases/v3.0.md`. What is new since v2.1:
- `÷` by a **two-digit** number: `1000/37=` shows `27.0̅2̅7̅`, `17/50=` shows `0.34`, `1/97=` shows `0.01030927…` (the first 8 digits, cut, not rounded). `ss02` shows `1000/37=27r1`. A three-digit divisor shows nothing.
- `=?` marks an expression that was recognised but got no result.
- `+` and `−` are cheaper: a short frame of 29 rods unless a number has more than 20 integer digits (growth 13.25x, was 48.25x).
- A keycap or VS16 inside a number makes the text inert on HarfBuzz and CoreText (not in Chrome and Firefox).
- Regular: 4,005 glyphs, WOFF2 58,592 B. Tests ALL GREEN (471,949 HarfBuzz cases, 378,122 forced-abort shapings with 0 wrong), including real Safari. Windows is not tested.
- Decided (24 Dec 2026, D61): dates such as `12/25=` compute (`0.48`); `2+2=X 5` (an invisible covered character beside the space before a written answer shows `2+2=4 5`) stays a documented limit; the `=?` drawing D is the shipped one. The hidden-character wrong-number case (RT7 F1) is fixed and the README host rules are corrected.
- Next after v3.0 was v3.1 (done, see above).
The sections below were written for v2 and v2.1; the v3.0 figures above replace the sizes and counts in them.

## What's ready

| Font | Syntax | Notes |
|---|---|---|
| **GlyphCalc** (default) | `129+871=` | Loose: a sum can start anywhere |
| **GlyphCalc Strict** | `=129+871=` or ` 129+871=` | Must start after `=` or a space; safest when a page splits text |
| **GlyphCalc LCD** | like the default | Optional; colour digits (COLR) |

Operations (v2 release candidate, not tagged):
- `+` and `−`: up to **160 digits before the point and 8 after**, a signed first number (`-3+5=2`), and chains of 2 to 4 numbers left to right (`12-4+7=15`, `1.5+2.25-0.75=3.00`). The result keeps the longest number's fraction length (`1.50+2.5=4.00`).
- `×` of two numbers of up to **20 digits** each (`12×34=408`, `512*512=262144`). `÷` by one digit gives the exact decimal with the repeating digits barred (`17÷5=3.4`, `22÷7=3.1̅4̅2̅8̅5̅7̅`; `÷0` gives `E`); turn on the stylistic set `ss02` for the remainder form `3r2` (v2.1, D55; verified ALL GREEN, real Safari included). `×` and `÷` take no decimals, sign or chain.
- Left alone: dates and phone numbers (`2024-12-23=`, `555-123-4567=`), `10-2-3=` (type `10−2−3=` with U+2212 to compute it), written answers (`2+2= 5`), `1 000+1=`, `0x10+1=`, `2+3*4=`, a fifth number in a chain.

**The promise (D51):** an expression shows its correct result, nothing, or pending blocks (▮) possibly followed by the true last digits of its result. It never shows a number that isn't its result. Blocks appear only on HarfBuzz 15.2 and newer, when a very long line stops partway.

## What's been checked, and how

Figures are D53's and D54's and `glyphcalc/tests/reports/`; they come from the sub-agent's full run (ALL GREEN). The orchestrator's full re-run on merged main `5d98de4` was ALL GREEN (2,415 s, real Safari included). A new `run_all.sh` overwrites the reports.

- **Shaping tests:** 290,447 (Regular) and 290,476 (Strict) HarfBuzz cases, 3,163 CoreText cases per font, 288 structural invariants. **0 wrong.**
  CoreText's glyph output is identical to HarfBuzz's (3,154 of 3,154 streams).
- **Browsers:** in-page checks pass in Chrome (97/97), Firefox (95/95) and WebKit (86/86). Real Safari 17.6 passes 86/86.
- **Live typing in Chrome:** automated keystrokes, backspace, editing in the middle. All pass (0 failures). A control font without the fix fails, which proves the test works.
- **PDF text layer:** printing to PDF from Chrome, WebKit and Firefox gives the typed text back (Regular 26/26, Strict 17/17 on each). The result is never in the text layer.
- **Abort safety:** forced aborts on uharfbuzz 15.0 gave 0 wrong answers (blank, or on a line of several sums, some sums answered and some blank). The same sweep on the real HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0: 0 wrong. Pending blocks (▮) appear on 15.2.0 only. A font from before the fix shows 5,948 wrong on 15.2.0, so the test sees the bug.
- **Red team:** RT1 to RT3 answered; RT4 (3 attackers on the finished multiplication build) found misreads (`10 - 3+2=5`, `2+2≠5`, look-alike characters), a PDF text-layer problem, small-caps splits, vertical-text metrics and HarfBuzz 15.2's changed abort rule; all fixed (D49 to D51) or documented as host rules. **RT5, a second round on the fixed build, is done: misread fixes in D54 (done and verified, ALL GREEN on merged main).**
  - The GSUB-drop risk you asked about is measured on 6 HarfBuzz versions on every full run. v2 uses 3.5 to 4.8% of the budget on 3.4.0 and later, and 8.2% on HarfBuzz 2.6.4 (`hb-versions.json`).
- **Coverage:** every mapping in the font is either observed (13,611) or proven unreachable (3,085); 13,611 of 13,611 reachable (D44, D53, D54).
- **Fuzzing:** about 1.9M random strings, 0 wrong answers from the arithmetic logic (a v1-build figure; not repeated for v2).

## Known limits (documented, not bugs we can fix in a font)

Host rules for any page or app (full list in `glyphcalc/README.md`, "Host rules"):

- one font file, never sliced by `unicode-range`; `font-synthesis: none`
- `white-space: nowrap` (or `pre`), or an NBSP after `=`; one plain text node per expression
- Chrome canvas needs `ctx.textRendering = "optimizeLegibility"`
- keep lines that hold expressions under 10,000 characters
- tagged PDFs, read with an ActualText-aware viewer
- Strict for untrusted text and for anything that splits runs

Limits:

- **Spaces split a sum.** `1 000+1=` is left alone, however many spaces (D40).
- **Firefox and WebKit run splits:** Firefox at a no-break space (with no ordinary space on the line) and at ZWSP; WebKit at elements, SHY and ZWSP. The default font can then compute the part after the split (`1 000+1=1`; `1`, SHY, `29+871=` shows 900); Strict shows nothing.
- **Old Linux HarfBuzz (≤ 2.7, e.g. Ubuntu 22.04 apps), Arabic, Hebrew and other right-to-left text:** Strict
  never computes there (fixed, D41). Regular can show a false line for an expression typed backwards after
  such text. Browsers are unaffected.
- **Old HarfBuzz 2.x, very many one-digit sums on one line:** a line of 43 or more packed `1+1= ` shows no result at all. Never a wrong digit (D38, D52).
- **Pending blocks (▮)** on HarfBuzz 15.2 and newer when a very long line runs out of budget (D51). Never a wrong digit.
- **A sum is about 7 times slower than in v1:** `12+30=` 238 µs (v1: 35 µs), 160 + 160 digits about 9 ms (D53).
- **A product of two 20-digit numbers** takes about 4.4 ms to shape (`512*512=` about 0.35 ms); many of them on one line re-shape noticeably on each edit.
- **Long lines are slow:** about 0.1 ms per character; 100,000 characters took 10 s in Chrome. CoreText runs no GSUB over 10,240 UTF-16 units (blank, never wrong).
- **WebKit upright vertical text** draws this font sideways (cosmetic).
- **The answer is not text:** copy, search, screen readers and PDF text see only what was typed.
- **Subsetting:** use `pyftsubset` or don't subset. hb-subset is now fixed via a CLOSURE lookup.

## Needs you

1. **Windows / DirectWrite:** not tested; no Windows machine here. The multiplication grid and the chain passes are untested there too.
2. **The repo is private:** https://github.com/miri-san-so/glyphcalc. Make it public when you're ready.
3. **Release v2:** the orchestrator's full re-run after D54 is done (ALL GREEN); tag `v2.0` (dated 2026-12-23). v2 is the release candidate; decimals, a signed first number and chains (D52, D53), N×N multiplication (D43) and the `ss01` bead digits (D39) are built.
4. **Not in v2 (v3 candidates, D46):** a visible `=?` for an expression without a result (it conflicted with abort safety until the prototype showed how to keep it fail-closed), tiered rods, multi-digit division. The demo page has no `ss01` switch yet.

## Where to read more

- `PLAN.md`: the plan, with diagrams and simple English.
- `research/DECISION-LOG.md`: every decision, what changed after each objection, and why.
- `research/RT1-*`, `RT2-*`, `RT3-*`: the three red-team reports.
- `glyphcalc/README.md`: build, test (`sh tests/run_all.sh`), host rules.
- `docs/`: one page per version (`versions/v1.md`, `v2.md`, `v3.md`) and `CHANGELOG.md`.
