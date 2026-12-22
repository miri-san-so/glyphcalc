"""Test 8e: a chain-context lookup that recurses into itself (loop emulation) and the nesting limit.

Lookup 0 TOB: a -> b (Type 1). Lookup 1 REC: Type 6 fmt 3, input [a][a], records (0 -> TOB), (1 -> REC).
Lookup 2 AFTER: c -> y (forward Type 1, runs after REC). Lookup 3 FINAL: rsub e' by f (Type 8).
Feature = [REC, AFTER, FINAL].
"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
import hbtest
from hbtest import (shape_cli, shape_py, run_length_string, make_single_subtable, make_chain_format3,
                    make_lookup, build_font_programmatic)
from fontTools.ttLib.tables import otTables
from fontTools.otlLib import builder as otl_builder

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
glyph_names = ["a", "b", "c", "e", "f", "y"]
glyph_map = {name: index + 1 for index, name in enumerate(glyph_names)}
cmap = {ord(name): name for name in ["a", "c", "e"]}
reverse_subtable = otTables.ReverseChainSingleSubst()
reverse_subtable.Format = 1
reverse_subtable.Coverage = otl_builder.buildCoverage(["e"], glyph_map)
reverse_subtable.BacktrackCoverage = []
reverse_subtable.LookAheadCoverage = []
reverse_subtable.Substitute = ["f"]
lookups = [
    make_lookup(1, [make_single_subtable({"a": "b"})]),
    make_lookup(6, [make_chain_format3([], [["a"], ["a"]], [], [(0, 0), (1, 1)], glyph_map)]),
    make_lookup(1, [make_single_subtable({"c": "y"})]),
    make_lookup(8, [reverse_subtable]),
]
path = f"{FONT_DIR}/t8e_recursion.ttf"
build_font_programmatic(glyph_names, cmap, lookups, [1, 2, 3], path)
for run_length in [2, 10, 30, 60, 63, 64, 65, 66, 100, 200]:
    text = "a" * run_length + "ce"
    cli = run_length_string(shape_cli(path, text))
    failures_before = len(hbtest.SHAPE_FAILURES)
    py = run_length_string(shape_py(path, text)[0])
    flag = " [hb_shape_full FALSE]" if len(hbtest.SHAPE_FAILURES) > failures_before else ""
    print(f"a*{run_length} c e -> 14.2.1: {cli} | 15.0.0{flag}: {py}")
