Tiered + / - rods (v3 research prototype). Reproduce from the repository root.

Generator (edited copies; diff shows the patch):
    diff glyphcalc/src/gsub_program.py    research/artifacts/v3/tiers/tiers_gsub_program.py
    diff glyphcalc/src/glyph_inventory.py research/artifacts/v3/tiers/tiers_glyph_inventory.py

Build (fonts land in research/artifacts/v3/tiers/build/):
    python3 glyphcalc/src/build_font.py --boundary loose --output-dir research/artifacts/v3/tiers/build/baseline
    python3 research/artifacts/v3/tiers/build_tiers_font.py --tier1 10,20,40
    python3 research/artifacts/v3/tiers/build_tiers_font.py --tier1 20 --boundary strict

a. Correctness (uharfbuzz vs the Python oracle):
    T=research/artifacts/v3/tiers
    python3 glyphcalc/tests/test_harfbuzz.py --font $T/build/GlyphCalcTiers-W1_20-Regular.ttf \
        --display $T/build/GlyphCalcTiers-W1_20-Regular.display.json --exhaustive \
        --report $T/results/harfbuzz-W1_20-Regular.json
    python3 glyphcalc/tests/test_harfbuzz.py --style Strict --font $T/build/GlyphCalcTiers-W1_20-Strict.ttf \
        --display $T/build/GlyphCalcTiers-W1_20-Strict.display.json --exhaustive \
        --report $T/results/harfbuzz-W1_20-Strict.json
    (W1 = 10 and 40: the same without --exhaustive, Regular)
    python3 $T/test_tiers.py --per-pair 10 --multi 1000            -> results/test_tiers.json

b, c, d, e, f, i. Time, ops per version, growth, packed lines, sanitizer, cross-version:
    python3 $T/measure_tiers.py                                      -> results/measure_tiers.json
    (hbops binaries: tiers_constants.HBOPS_BIN_DIR; sanitizer drivers: tiers_constants.SANITIZER_BIN_DIR)

g. Forced-abort safety:
    python3 $T/abort_tiers.py --fonts 20                             -> results/abort_tiers.json
    python3 $T/abort_tiers.py --fonts 10,40,20-Strict

h. CoreText:
    swiftc -O glyphcalc/tests/coretext/ctbatch.swift -o $T/build/ctbatch
    python3 $T/coretext_tiers.py --fonts 20,10,40,baseline          -> results/coretext_tiers.json
