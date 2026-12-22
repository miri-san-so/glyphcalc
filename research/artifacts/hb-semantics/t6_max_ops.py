"""Test 6: measure how many chain-context passes complete before HarfBuzz's max_ops budget runs out,
and what the output looks like when it does.

Every pass is the same Type 6 rule `sub [c0..c_{P-1}]' lookup INC;` where INC (lookup 0) is one shared
Type 1 lookup c_k -> c_{k+1}. Every glyph fires in every pass, so after P passes every glyph is c_P.
Mode 'single' uses plain Type 1 lookups (no nesting) instead.
A final reverse-chaining lookup (rsub e' by f) tests whether lookups after a failure still run.
"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
import hbtest
from hbtest import (shape_cli, shape_py, run_length_string, make_single_subtable, make_chain_format3,
                    make_lookup, build_font_programmatic)
from fontTools.ttLib.tables import otTables
from fontTools.otlLib import builder as otl_builder

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
PASS_COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
MODE = sys.argv[2] if len(sys.argv) > 2 else "chain"

counter_glyphs = [f"c{index}" for index in range(PASS_COUNT + 1)]
glyph_names = counter_glyphs + ["e", "f"]
glyph_map = {name: index + 1 for index, name in enumerate(glyph_names)}
glyph_map[".notdef"] = 0
cmap = {ord("a"): "c0", ord("e"): "e"}
lookups = []
if MODE == "chain":
    lookups.append(make_lookup(1, [make_single_subtable({f"c{index}": f"c{index + 1}" for index in range(PASS_COUNT)})]))
    shared_pass = make_lookup(6, [make_chain_format3([], [counter_glyphs[:-1]], [], [(0, 0)], glyph_map)])
    for index in range(PASS_COUNT):
        lookups.append(shared_pass)  # identical passes: fontTools aliases one Lookup table body
    pass_indices = list(range(1, PASS_COUNT + 1))
else:
    shared_pass = make_lookup(1, [make_single_subtable({f"c{index}": f"c{index + 1}" for index in range(PASS_COUNT)})])
    for index in range(PASS_COUNT):
        lookups.append(shared_pass)
    pass_indices = list(range(0, PASS_COUNT))
reverse_subtable = otTables.ReverseChainSingleSubst()
reverse_subtable.Format = 1
reverse_subtable.Coverage = otl_builder.buildCoverage(["e"], glyph_map)
reverse_subtable.BacktrackCoverage = []
reverse_subtable.LookAheadCoverage = []
reverse_subtable.Substitute = ["f"]
lookups.append(make_lookup(8, [reverse_subtable]))
font_path = f"{FONT_DIR}/t6_{MODE}_{PASS_COUNT}.ttf"
stats = build_font_programmatic(glyph_names, cmap, lookups, pass_indices + [len(lookups) - 1], font_path)
print(f"mode={MODE} passes={PASS_COUNT} build={stats}")
for text_length in [1, 4, 8, 16, 32, 100, 1000]:
    text = "a" * text_length + "e"
    cli_result = run_length_string(shape_cli(font_path, text))
    failures_before = len(hbtest.SHAPE_FAILURES)
    py_result = run_length_string(shape_py(font_path, text)[0])
    if len(hbtest.SHAPE_FAILURES) > failures_before:
        py_result = "[hb_shape_full returned FALSE] " + py_result
    print(f"  len={text_length + 1:5d}: 14.2.1 -> {cli_result[:100]}\n              15.0.0 -> {py_result[:100]}")
