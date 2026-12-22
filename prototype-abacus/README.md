# prototype-abacus: fixed-frame ("abacus rods") calculator fonts

Fonts whose GSUB tables compute `A+B=`, `A-B=` (AbacusCalc) and `A*B=` / `A×B=` (AbacusMul)
while the text is shaped. The number of GSUB passes is a constant that does not depend on the
maximum operand width W. The write-up is in `../research/08-abacus-and-unconventional.md`.

## Idea in one paragraph

An abacus has a fixed number of rods, so column k always sits in the same place. The font gets the
same property by inserting exactly W+1 result rods after `=`. Then rod k is always W+2 glyphs after
b_k. While the font computes, the B digits, the operator and `=` are GDEF marks, so in an
IgnoreMarks lookup rod k is always W+1 glyphs after a_k. Both distances are constants. One
chain-context rule per digit value can therefore read every column in a single pass. HarfBuzz's
`HB_MAX_CONTEXT_LENGTH` (64) limits only the input sequence, not the backtrack, so W is limited by
cost (about O(W²) per expression), not by the engine. We tested up to W = 1024.

## Files

| file | purpose |
|---|---|
| `constants.py` | every shared name/number (glyph templates, lookup names, paths) |
| `glyph_names.py` | glyph naming helpers and inventories (add/sub fonts) |
| `glyph_outlines.py` | placeholder outlines: seven-segment digits, operators, soroban bead rods |
| `fea_abacus.py` | .fea generator for add/sub; variants `merged` (7 passes), `split` (8), `compact` (5) |
| `build_font.py` | builds `build/AbacusCalc-W{W}-{variant}.ttf` + `.fea` + `.stats.json` |
| `test_font.py` | random, edge-case, invalid, multi-expression and fuzz tests vs a reference model |
| `exhaustive_test.py` | every operand pair for small W (W=3: 2,464,200 cases) |
| `bench.py` | shaping time vs operand length N and frame width W (uharfbuzz) |
| `fea_multiply.py`, `build_multiply.py`, `test_multiply.py` | 2-D soroban-grid multiplication (7 passes) |
| `fea_boards.py`, `build_boards.py`, `bench_boards.py` | multi-board variant: B boards × W_b rods, per-board mark-filtered reads (2B+6 passes) |
| `make_demo.py` | self-contained HTML demo (font embedded) + headless Chrome screenshot |
| `results/` | JSON test and benchmark outputs |
| `demo/` | demo pages and Chrome screenshots |

## Reproduce

```sh
cd prototype-abacus
python3.12 build_font.py --width 16 --variant compact
python3.12 test_font.py  --width 16 --variant compact --count 3000                 # uharfbuzz
python3.12 test_font.py  --width 16 --variant compact --backend hb-shape            # HarfBuzz 14.2.1 CLI
python3.12 test_font.py  --width 16 --variant compact --backend coretext --no-unmapped
python3.12 exhaustive_test.py --width 3 --variant compact
python3.12 bench.py --widths 8 16 32 64 128 --variant merged
python3.12 build_multiply.py --width 8 && python3.12 test_multiply.py --width 8
python3.12 build_boards.py --boards 4 --board-width 25
python3.12 test_font.py --width 100 --font build/AbacusBoards-4x25.ttf
python3.12 make_demo.py --width 16 --variant compact --multiply-width 8 --screenshot \
    --profile-dir /tmp/some-fresh-chrome-profile
```

Syntax: `A op B =`, where A and B are runs of 1..W digits (leading zeros allowed) and op is `+`, `-`,
`*` or `×`. The `=` must not be followed by a digit, and A must start the text or follow a space.
Any other input is left untouched. Results may be negative. Result glyphs are underlined. Leading
zeros are zero-width blanks. Feature `ss01` draws result digits as soroban rods.

`--no-unmapped` matters for CoreText and browsers. A character that the font lacks (for example a
letter) splits the shaping run because of font fallback, so it acts like the start of the text
rather than an invalid predecessor.

## Engine limits found

- **CoreText** stops applying GSUB lookups once the glyph count exceeds 128 × the input character
  count. Add/sub therefore works for W ≤ 507 (`0+0=` at W=508 fails). The multiplication grid should
  stay below about W = 60 there.
- **HarfBuzz `max_ops`** (4096 × input length) is charged the span of every matched context of
  ≤ 255 glyphs. The multiplication grid exhausts it for some inputs from W = 24 up. The buffer is then
  marked unsuccessful: uharfbuzz raises `MemoryError` and `test_font.py` records
  `<buffer-unsuccessful>`. No wrong digits were observed. Add/sub is unaffected.

Full write-up: `../research/08-abacus-and-unconventional.md`.
