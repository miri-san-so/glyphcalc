# Overnight report: 23–24 December 2026

> **Update, 24 Dec, midday:** you reviewed the RC on macOS and approved it. v3.0 is **released**: tag `v3.0`, merged
> into `main`, with designer, copyright and the SIL OFL 1.1 license in the fonts (D61). Your decisions: drawing D;
> `12/25=` computes; `2+2=X 5` stays documented. v3.1 research (smaller fonts, 3-digit division) is on `v3-size` and
> `v3-compact`.

You asked me to take GlyphCalc to v3 overnight, run agents in parallel, check their work, and not tag v3 without you.

**Short version.** The v3.0 release candidate is on branch `v3-rc` (bb803a0). The full suite passed on it, including real
Safari. It is **not tagged and not merged into `main`**: that is for you to decide after review. Four decisions are
waiting for you at the end of this file.

## What is in v3.0 (branch `v3-rc`)

| Feature | What you see | Decision record |
|---|---|---|
| Tiered rods | The same answers, but up to 20 digits use a small frame. `1+1=` goes from 193 to 53 glyphs and runs about 4× faster. The worst growth for + / − falls from 48.25× to 13.25×. | D56 |
| `=?` mark | When an expression is recognised but gets no answer (too long, or the shaper stopped early), its `=` draws as `=?` in one cell (drawing D). A plain `=` now stands only beside a full, correct answer, apart from the documented gaps. | D57 |
| Multi-digit division, option (c), divisors of 2 digits | `1000/37=27.0̅2̅7̅`, `17/50=0.34`, `1/12=0.083̅`, `1/97=0.01030927…` (8 digits, cut, with `…`). With `ss02`: `1000/37=27r1`. Divisors of 3 or more digits show nothing. | D58 |
| Keycap and hidden-character fixes | `1⃣+1=` and `1️⃣2+3=` show nothing; invisible TAG and Mongolian selector characters inside a number no longer let part of it compute (this was a wrong-looking number on every HarfBuzz since v2.1). | D60 |
| Formal proof of + / − | Every `A+B=` and `A-B=` with operands of up to 8 digits shows exactly the right answer on the final v3.0 font (3.7 × 10¹⁶ sums). This is proven relative to a model of HarfBuzz 15.0 that was checked against real HarfBuzz, for shapings that complete. | D59 |
| Faster tests | `sh tests/run_all.sh --parallel` takes 16 to 20 minutes, against 46 before. Its reports are identical to a sequential run's. This is already on `main`. | — |

**Final sizes:** Regular WOFF2 58,228 B (v2.1: 36,240 B; the division grid accounts for most of the increase), 4,005 glyphs,
163 lookups.

## How it was checked

- **Final full run** on the exact fonts on `v3-rc`, `run_all --parallel` with real Safari: **ALL GREEN, 0 skipped**,
  16.5 min. Log: `research/artifacts/v3/rc/run_all-parallel-safari-final.log`.
  - Invariants: 390/390.
  - HarfBuzz: about 472,000 lines per style.
  - CoreText: 3,580/3,580.
  - Browsers: Chrome 114/114, Firefox 112/112, WebKit 103/103, Safari 103/103.
  - Also passed: PDF text, live typing, the HarfBuzz version matrix (12/12), the abort sweeps on real engines, and the
    negative controls (which must fail, and did).
- **Cut-off safety on the merged font:** 378,122 cut points over 24 real-engine sweeps, plus forced aborts in
  uharfbuzz: 0 wrong, 0 misleading `=`, 0 false `=?`.
- **Red teams:**
  - RT6-A on tiers: nothing wrong caused by the tiers.
  - RT6-B on division: nothing wrong caused by the grid.
  - RT7 on the combined candidate: one real wrong-number case (hidden characters), now fixed, plus host problems, now
    documented in the README's corrected host rules.
- **My own checks** on each step: I rebuilt the fonts to confirm they reproduce byte for byte, checked spot lines by
  hand, and re-ran the 8-digit proof on the final font.

## What happened on `main` overnight

`main` holds the formal proof (D59), the faster tests, and two test-harness fixes:
- the Firefox screenshot race;
- the live-typing control font. Since the parallel-test change, the negative control could load a stale font, so a
  passing control proved nothing.

The fonts on `main` are still v2.1.

## Known limits that remain (all documented)

- Browsers can split text at invisible characters (zero-width space, joiners, variation selectors). The font cannot see
  across a split, so in Regular a split inside a number can draw a wrong-looking result. Strict holds against that, but
  not against a written answer after a split. The README now lists these per browser. Its old advice to join an answer
  with a no-break space was wrong (it makes Strict compute in Firefox) and has been removed.
- The keycap fix does not reach Chrome and Firefox on macOS, because they draw a digit plus VS16 with an emoji font.
- A bare `=` still appears for cut-offs very early in shaping, and for × or ÷ with more than 20 digits in A.
- Division uses only 2-digit divisors: 3 digits would exceed the 64× growth target (measured 68.8×).
- The GSUB is close to the sanitizer limit: 2,042 of the 2,048 subtables that keep 8 sanitizer walks.
- Not tested: DirectWrite (Windows). You said you would take those screenshots.

## Decisions for you

1. **Tag v3.0?** If you are happy after review, merge `v3-rc` into `main` and tag `v3.0`. I have not done either.
2. **`=?` drawing.** The default is D: a narrow `=` with a full-height `?`, in one cell. The other drawings are on the
   contact sheet `research/artifacts/v3/qmark-v2/results/design_sheet_14px_zoom.png`, on branch `v3-qmark`. Switching is
   a one-line change (`--qmark stacked:A` etc.). You can also ship `=?` turned off (`--qmark off`).
3. **Dates such as `12/25=`.** These now compute (`0.48`). Dates with a year (`2024/12/24=`), file paths and URLs
   don't. This was already v2.1's rule for `12/5=`; the new division gives it more reach. I recommend keeping it.
4. **`2+2=X 5`.** An invisible character beside the space before a written answer shows `2+2=4 5`. For VS16 this is
   slightly worse than v2.1, which showed nothing. Closing it needs new GSUB subtables, and the budget has 3–6 left. I
   recommend leaving it documented.

## Where things are

- **Release candidate:** branch `v3-rc` (bb803a0). Release notes: `docs/releases/v3.0.md`. What changed:
  `docs/versions/v3.md`.
- **Decision log:** D56 to D60 in `research/DECISION-LOG.md` on `v3-rc`.
- **Red-team reports:**
  - `research/RT6-A-tiers.md` (branch `rt6-tiers`)
  - `research/RT6-B-div.md` (`rt6-div`)
  - `research/RT7-rc.md` (`rt7-rc`)
  - `research/RT7-fix.md` (`v3-rc`)
- **Explainer:** branch `v3-rc-explainer` (6e61e30). The claude.ai artifact "How GlyphCalc computes" is updated to
  the v3.0 RC: https://claude.ai/artifact/SQGaZQ6QRyTLqoM3U9b27K. It is still private to you.
- **Not started:** DirectWrite screenshots (yours), K = 3 division restructuring, n = 8 proof of chains, and the
  remaining v3 research items (precedence, brackets) in `docs/versions/v3.md`.
