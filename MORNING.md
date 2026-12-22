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

## What's ready

| Font | Syntax | Notes |
|---|---|---|
| **GlyphCalc** (default) | `129+871=` | Loose: a sum can start anywhere |
| **GlyphCalc Strict** | `=129+871=` or ` 129+871=` | Must start after `=` or a space; safest when a page splits text |
| **GlyphCalc LCD** | like the default | Optional; colour digits (COLR) |

Operations: `+` and `−` up to 20 digits each; `×` and `÷` by one digit (`÷` gives `3r2`; `÷0` gives `E`).

## What's been checked, and how

- **Shaping tests:** about 162,000 HarfBuzz cases per font, plus 1,919 CoreText cases. **0 wrong.**
  CoreText's glyph output is identical to HarfBuzz's.
- **Browsers:** real screenshots in Chrome, Firefox, WebKit and Safari. I looked at them myself.
- **Live typing in Chrome (the hard one):** automated keystrokes, backspace, editing in the middle.
  All pass. A control font without the fix fails, which proves the test works.
- **Abort safety:** 12,020 forced shaping aborts per font gave 0 wrong answers (blank instead).
- **Red team, 3 agents:** every objection has a written defense in `research/DECISION-LOG.md`.
  - The GSUB-drop risk you asked about is measured on 6 HarfBuzz versions. v1 uses 2–5% of the
    budget, and at most 7% under hostile glyph orders.
- **Fuzzing:** about 1.9M random strings, 0 wrong answers from the arithmetic logic.

## Known limits (documented, not bugs we can fix in a font)

- **Spaces split a sum.** `1 000+1=` is left alone.
- **Firefox and no-break spaces:** with a no-break space and no ordinary space on the line, Firefox splits
  the run. The default font then shows `1 000+1=1`; Strict shows nothing.
- **Old Linux HarfBuzz (≤ 2.7, e.g. Ubuntu 22.04 apps), Arabic-script LTR text:** Strict can show a
  wrong order. Browsers are unaffected.
- **Chrome, long wrapping paragraphs of many sums:** slow (10,000 sums take ~4 s). Use
  `white-space: nowrap` (host rule).
- **Subsetting:** use `pyftsubset` or don't subset. hb-subset is now fixed via a CLOSURE lookup.

## Needs you

1. **Windows / DirectWrite:** not tested; no Windows machine here.
2. **The repo is private:** https://github.com/miri-san-so/glyphcalc. Make it public when you're ready.
3. **Not built yet:** the "?" box for aborted sums (it conflicts with abort safety) and `ss01` soroban
   bead digits. Both are v2 ideas in PLAN.md.

## Where to read more

- `PLAN.md`: the plan, with diagrams and simple English.
- `research/DECISION-LOG.md`: every decision, what changed after each objection, and why.
- `research/RT1-*`, `RT2-*`, `RT3-*`: the three red-team reports.
- `glyphcalc/README.md`: build, test (`sh tests/run_all.sh`), host rules.
