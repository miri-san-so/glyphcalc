# Good morning: GlyphCalc status

## 2-minute test

```sh
cd ~/Desktop/apps/font-calculator/glyphcalc
python3 -m http.server 8000      # then open http://localhost:8000/demo/
```

Type `129+871=` in the box. The font draws `1000`, underlined. No JavaScript does the math.
Click any example card to try it. Radio buttons switch between the three fonts.
(The README says double-clicking `demo/index.html` also works. If the digits look plain, use the
server above: some browsers block fonts loaded from a parent folder over `file://`.)

To use it anywhere on the Mac, double-click `glyphcalc/fonts/GlyphCalc-Regular.ttf` → *Install Font*.
Then try it in TextEdit or Pages, set in GlyphCalc. Keep each sum on one line, with no spaces inside it. Several sums on a line, separated by spaces, all compute.
To see the soroban-rod display, turn on the stylistic set `ss01` (CSS `font-feature-settings: "ss01"`; the demo page has no switch for it yet).

## What's ready

| Font | Syntax | Notes |
|---|---|---|
| **GlyphCalc** (default) | `129+871=` | Loose: a sum can start anywhere |
| **GlyphCalc Strict** | `=129+871=` or ` 129+871=` | Must start after `=` or a space; safest when a page splits text |
| **GlyphCalc LCD** | like the default | Optional; colour digits (COLR) |

Operations: `+` and `−` up to **169 digits** each (v2); `×` and `÷` by one digit (`÷` gives `3r2`; `÷0` gives `E`).

## What's been checked, and how

- **Shaping tests:** about 167,500 HarfBuzz cases per font (167,463 and 167,503, D41), plus 2,299 CoreText cases. **0 wrong.**
  CoreText's glyph output is identical to HarfBuzz's.
- **Browsers:** in-page checks pass in Chrome (53/53), Firefox (52/52 + 1 known) and WebKit (48/48 + 3 known); the v1 screenshots were checked by eye, the v2 ones not re-checked. Safari was not re-run on v2.
- **Live typing in Chrome (the hard one):** automated keystrokes, backspace, editing in the middle.
  All pass. A control font without the fix fails, which proves the test works.
- **Abort safety:** 12,020 forced shaping aborts per font gave 0 wrong answers (blank, or on a line of several sums, some sums answered and some blank).
- **Red team, 3 agents:** every objection has a written defense in `research/DECISION-LOG.md`.
  - The GSUB-drop risk you asked about is measured on 6 HarfBuzz versions on every full run. v2 uses
    2.9 to 4.8% of the budget on 3.4.0 and later, and 11.6% on HarfBuzz 2.6.4 (`hb-versions.json`).
- **Fuzzing:** about 1.9M random strings, 0 wrong answers from the arithmetic logic (a v1-build figure; not repeated for v2).

## Known limits (documented, not bugs we can fix in a font)

- **Spaces split a sum.** `1 000+1=` is left alone, however many spaces (D40).
- **Firefox and no-break spaces:** with a no-break space and no ordinary space on the line, Firefox splits
  the run. The default font then shows `1 000+1=1`; Strict shows nothing.
- **Old Linux HarfBuzz (≤ 2.7, e.g. Ubuntu 22.04 apps), Arabic, Hebrew and other right-to-left text:** Strict
  never computes there (fixed, D41). Regular can show a false line for an expression typed backwards after
  such text. Browsers are unaffected.
- **Old HarfBuzz 2.x, very many one-digit sums on one line** (`1+1= ` repeated 48 to 51 times on 2.6.4):
  the whole line shows no result. Never a wrong digit (D38).
- **A sum is about 2x slower than in v1** (`12+30=` about 56 µs, 169+169 digits about 2.6 ms on my run).
- **Chrome, long wrapping paragraphs of many sums:** slow (10,000 sums take ~4 s). Use
  `white-space: nowrap` (host rule).
- **Subsetting:** use `pyftsubset` or don't subset. hb-subset is now fixed via a CLOSURE lookup.

## Needs you

1. **Windows / DirectWrite:** not tested; no Windows machine here.
2. **The repo is private:** https://github.com/miri-san-so/glyphcalc. Make it public when you're ready.
3. **Not built yet:** the "?" box for aborted sums (it conflicts with abort safety). N×N multiplication and
   decimals, a negative first number and chains are in progress for v2 (`docs/versions/v2.md` section 12).
   `ss01` bead digits are built (D39).

## Where to read more

- `PLAN.md`: the plan, with diagrams and simple English.
- `research/DECISION-LOG.md`: every decision, what changed after each objection, and why.
- `research/RT1-*`, `RT2-*`, `RT3-*`: the three red-team reports.
- `glyphcalc/README.md`: build, test (`sh tests/run_all.sh`), host rules.
- `docs/`: one page per version (`versions/v1.md`, `v2.md`, `v3.md`) and `CHANGELOG.md`.
