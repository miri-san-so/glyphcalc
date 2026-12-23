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

Operations: `+` and `−` up to **169 digits** each (v2); `×` of two numbers of up to **20 digits** each (v2, D43: `12×34=408`, `512*512=262144`); `÷` by one digit (`÷` gives `3r2`; `÷0` gives `E`).

## What's been checked, and how

- **Shaping tests:** about 267,600 HarfBuzz cases per font (267,574 and 267,618, D43), plus 2,402 CoreText cases per font. **0 wrong.**
  CoreText's glyph output is identical to HarfBuzz's.
- **Browsers:** in-page checks pass in Chrome (56/56), Firefox (55/55 + 1 known) and WebKit (51/51 + 3 known); the v1 screenshots were checked by eye, the v2 ones not re-checked. Real Safari 17.6 also passes 51/51 + 3 known (same rows as WebKit).
- **Live typing in Chrome (the hard one):** automated keystrokes, backspace, editing in the middle.
  All pass. A control font without the fix fails, which proves the test works.
- **Abort safety:** 15,626 forced shaping aborts per font gave 0 wrong answers (blank, or on a line of several sums, some sums answered and some blank).
- **Red team, 3 agents:** every objection has a written defense in `research/DECISION-LOG.md`.
  - The GSUB-drop risk you asked about is measured on 6 HarfBuzz versions on every full run. v2 uses
    2.5 to 3.5% of the budget on 3.4.0 and later, and 6.4% on HarfBuzz 2.6.4 (`hb-versions.json`).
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
- **A sum is about 2x slower than in v1** (`12+30=` about 56 µs, 169+169 digits about 2.6 ms on my run on `90c18a4`; the grid build's test run gives 78 µs for `12+30=`).
- **A product of two 20-digit numbers** takes about 4.6 ms to shape (`512*512=` about 0.36 ms); many of them on one line re-shape noticeably on each edit.
- **Chrome, long wrapping paragraphs of many sums:** slow (10,000 sums take ~4 s). Use
  `white-space: nowrap` (host rule).
- **Subsetting:** use `pyftsubset` or don't subset. hb-subset is now fixed via a CLOSURE lookup.

## Needs you

1. **Windows / DirectWrite:** not tested; no Windows machine here.
2. **The repo is private:** https://github.com/miri-san-so/glyphcalc. Make it public when you're ready.
3. **Not built yet:** the "?" box for aborted sums (it conflicts with abort safety). Decimals, a negative first
   number and chains are in progress for v2 (`docs/versions/v2.md` section 12), and so is a coverage
   reachability analysis. `ss01` bead digits (D39) and N×N multiplication (D43) are built. A 20 × 20 digit product
   takes about 4.6 ms to shape (3.8 ms in Chrome layout); DirectWrite is untested.

## Where to read more

- `PLAN.md`: the plan, with diagrams and simple English.
- `research/DECISION-LOG.md`: every decision, what changed after each objection, and why.
- `research/RT1-*`, `RT2-*`, `RT3-*`: the three red-team reports.
- `glyphcalc/README.md`: build, test (`sh tests/run_all.sh`), host rules.
- `docs/`: one page per version (`versions/v1.md`, `v2.md`, `v3.md`) and `CHANGELOG.md`.
