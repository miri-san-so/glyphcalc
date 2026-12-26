# GlyphCalc

GlyphCalc is an OpenType font that does arithmetic while the text is shaped: type `129+871=` and the font draws `1000` after the `=`. There is no JavaScript, plug-in or app code. All of it is the font's `GSUB` table.

Current release: v4.0 (Version 4.000, tag `v4.0`, 2026-12-26).

## Try it

- Open `glyphcalc/demo/index.html` in Chrome, Firefox or Safari (it works from `file://`), type `129+871=`, and switch between the three fonts.
- Install a TTF from `glyphcalc/fonts/` (on macOS, double-click it and choose Install Font), then pick it in an app and type `129+871=`. Keep each expression on one line.
- Or use the WOFF2 on a web page. The full list of host rules is in [glyphcalc/README.md](glyphcalc/README.md), under "Host rules".

  ```html
  <style>
    @font-face { font-family: "GlyphCalc"; src: url("GlyphCalc-Regular.woff2") format("woff2");
                 font-display: block; }
    .glyphcalc { font-family: "GlyphCalc"; unicode-bidi: isolate; white-space: pre;
                 word-break: keep-all; font-synthesis: none; }
  </style>
  <span class="glyphcalc" dir="ltr">129+871=</span>
  ```

The three fonts:

| font | use |
|---|---|
| GlyphCalc (Regular) | the default; an expression may start at the start of a text run, after a space, or after most non-text characters |
| GlyphCalc Strict | an expression must follow a `=` or a space in the same run; use it for untrusted text, or where an app may split the text into several shaping runs; it shows no result instead of computing the part after a split |
| GlyphCalc LCD | like Regular, with the result drawn in COLRv0 "LCD" digits |

Two optional stylistic sets only change how a finished result is drawn, never what it says: `ss01` draws the result as soroban rods, and `ss02` shows a division as `q r rem` (for example `17÷5=3r2`). In CSS: `font-feature-settings: "ss01";`.

## What it supports

| operation | limits |
|---|---|
| `+` and `-` (or `−`) | up to 160 digits before the decimal point and 8 after, in each operand; 2 to 4 operands in a chain, evaluated left to right (`12-4+7=15`) |
| `×` or `*` | two integers of 1 to 20 digits each |
| `÷` or `/` | an integer of up to 20 digits divided by an integer of 1 to 20 typed digits; the exact decimal, or the first 8 fraction digits (truncated, not rounded) followed by `…`; divisors of 1 to 3 digits draw repeating digits with a bar |

- Decimals work with `+` and `-` (`1.5+2.25=3.75`; the result keeps the longest operand's fraction length). `×` and `÷` take no decimals.
- Only the first operand may be negative (` -3+5=2`), and results can be negative (`3-5=-2`).
- `7÷0=` shows `E`. There is no precedence, no brackets, and no chaining of `×` or `÷`.
- Anything outside the syntax is left as typed, for example `1+2=3`, dates such as `2024-12-23=`, and numbers with thousands separators.

The exact syntax and every limit are in [glyphcalc/README.md](glyphcalc/README.md).

## The promise

An expression shows its correct result, nothing, or pending blocks (▮) possibly followed by the true last digits of its result. It never shows a number that is not its result. Pending blocks appear only on HarfBuzz 15.2 or newer, when shaping stops part-way through a very long line. A recognised `=` that has no result draws `=?`. The promise is about what the font draws for the text it is given: a host that splits the text into several shaping runs changes the input, which is what the Strict font is for.

The result is drawn by the font and is not part of the text. Copy and paste, search, PDF text and screen readers see only what was typed.

## Where it runs

Tested engines: HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0 (six real builds), CoreText and Safari on macOS, Chrome, and Firefox. Windows DirectWrite and Android text stacks are untested.

HarfBuzz 2.6.4 caveat: a short line with a long divisor (for example `8/0000000000009=`) can use up to 99.41% of that engine's operation budget. No tested line crossed it, and a line that did would show nothing rather than a wrong number. Separately, the font's GSUB table survives 7 extra full sanitizer walks, not the 8 that v3.4 kept. Both are described in [docs/releases/v4.0.md](docs/releases/v4.0.md).

## Build and test

Run these from `glyphcalc/`. Requirements: Python 3 with `fonttools`, `uharfbuzz`, `brotli`, `opentype-sanitizer` and `Pillow`.

```sh
python3 src/build_font.py                                   # builds all three fonts into fonts/
SOURCE_DATE_EPOCH=1798000000 python3 src/build_font.py      # the reproducible build used for releases
```

With `SOURCE_DATE_EPOCH=1798000000` the fonts are byte-identical across builds. Without it the WOFF2 files vary by about 150 bytes.

```sh
sh tests/run_all.sh                           # build, then every test
sh tests/run_all.sh --no-safari --parallel    # skip the Safari window, run steps concurrently
```

`run_all.sh` stops at the first failing step. The full suite also needs `hb-shape` and `hb-subset` (`brew install harfbuzz`), the Xcode command-line tools (`swiftc`, for the CoreText tests), and Chrome and Firefox in `/Applications`. The six-engine HarfBuzz matrix needs `sh tests/hb_versions/build_harfbuzz.sh` once (network and a C++ compiler); without it those steps print a SKIPPED line. The suite was written on macOS. See [glyphcalc/README.md](glyphcalc/README.md), "Rebuild and test", for the single steps and all options.

## Repository map

| path | contents |
|---|---|
| `glyphcalc/src/` | the font builder: glyph outlines, glyph inventory, the GSUB program generator, `build_font.py` |
| `glyphcalc/tests/` | the test suite, the HarfBuzz version builds, browser and CoreText harnesses, and the JSON reports in `tests/reports/` |
| `glyphcalc/fonts/` | the built fonts, `GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2}` |
| `glyphcalc/demo/` | the demo page |
| `docs/` | [release notes](docs/releases/), [CHANGELOG.md](docs/CHANGELOG.md), [per-version pages](docs/versions/), [invariants.md](docs/invariants.md) (the rules every build keeps, and the known platform limits) |
| `docs/explainer/index.html` | an explainer page; open it in a browser from a local checkout |
| `thesis/` | a written account of the font: model, constructions, implementation and verification, engine limits |
| `research/` | design notes, red-team reports, and `DECISION-LOG.md`, which records every design decision with its evidence |

## License

The fonts are licensed under the SIL Open Font License 1.1 (`OFL.txt`). The code and documentation are licensed under the MIT License (`LICENSE`). Copyright 2026 miri-san-so.
