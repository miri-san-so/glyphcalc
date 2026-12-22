# GlyphCalc prototype

An OpenType font that adds and subtracts with GSUB alone. Typing `129+871=` renders
`129+871=1000`. Design and measurements: `../research/07-spike-results.md`.

## Build

```sh
python3 build_font.py --max-digits 20 --woff2   # -> build/GlyphCalc-N20.ttf (+ .woff2, .display.json, .stats.json)
```

Options:
- `--max-digits N` sets the maximum operand length (default 20).
- `--no-colr` disables the ghost-8 COLRv0 result glyphs.
- `--padding-glyphs` sets the HarfBuzz sanitizer padding. It is automatic for N > 100; `0` turns it off.
- `--output-dir` sets where the files are written.

The generated GSUB program is written to `build/glyphcalc.fea`.

## Test

```sh
python3 test_font.py --max-digits 20                       # random +/-, invalid, multi-expression, surrounded-by-text, hb-shape cross-check
python3 build_font.py --max-digits 2 && python3 test_font.py --max-digits 2 --exhaustive
```

Requirements: fontTools, uharfbuzz, brotli (WOFF2), and `hb-shape` at /opt/homebrew/bin.
`python3 -m ots <font> <out>` (opentype-sanitizer) checks that browsers will accept the font.

## Browser pages

Serve this folder, for example with `python3 -m http.server --directory prototype`, then open:
- `demo/test.html` (N=20, 22 cases)
- `demo/large.html` (N=400, with a JS width check)
- `demo/wrap.html` (line-wrapping behaviour)

Known limitation: in Chrome, a line break *inside* an expression (word-break: break-all) re-shapes the line fragments separately and can show a wrong result. Use `white-space: nowrap` on calculator text.
