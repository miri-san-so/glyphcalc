"""Tests 1 and 2: direction semantics of Type 8 (reverse chaining) and forward Type 6 chain context."""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from hbtest import build_font, shape_cli, shape_py, run_length_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
BASIC_GLYPHS = ["a", "b", "p", "q", "x", "y", "z"]
BASIC_CMAP = {ord(name): name for name in ["a", "b", "p", "q"]}
DIGIT_GLYPHS = [f"d{digit}" for digit in range(10)] + [f"d{digit}c" for digit in range(10)] + ["inc"]
DIGIT_CMAP = {**{ord(str(digit)): f"d{digit}" for digit in range(10)}, ord("+"): "inc"}

CASES = [
    ("t1a_rsub_lookahead_sees_output", BASIC_GLYPHS, BASIC_CMAP,
     "languagesystem DFLT dflt;\nfeature rlig { rsub a' [x p] by x; } rlig;", "a" * 200 + "p"),
    ("t1b_rsub_backtrack_sees_input", BASIC_GLYPHS, BASIC_CMAP,
     "languagesystem DFLT dflt;\nfeature rlig { rsub [p x] a' by x; } rlig;", "p" + "a" * 5),
    ("t2a_chain_backtrack_sees_output", BASIC_GLYPHS, BASIC_CMAP,
     "languagesystem DFLT dflt;\nfeature rlig { sub [p x] a' by x; } rlig;", "p" + "a" * 200),
    ("t2b_chain_lookahead_sees_input", BASIC_GLYPHS, BASIC_CMAP,
     "languagesystem DFLT dflt;\nfeature rlig { sub a' [x p] by x; } rlig;", "a" * 5 + "p"),
    # Real carry ripple: increment a 200-digit number with one reverse-chaining lookup.
    # dNc = digit N that has already absorbed the carry ("carry still pending to the left").
    ("t1c_rsub_increment_200_digits", DIGIT_GLYPHS, DIGIT_CMAP,
     "languagesystem DFLT dflt;\n"
     "@CARRY_IN = [d0c inc];\n"
     "feature rlig {\n"
     "  lookup INCREMENT {\n"
     "    rsub d9' @CARRY_IN by d0c;\n"
     "    rsub [d0 d1 d2 d3 d4 d5 d6 d7 d8]' @CARRY_IN by [d1 d2 d3 d4 d5 d6 d7 d8 d9];\n"
     "  } INCREMENT;\n"
     "} rlig;", "1" + "9" * 199 + "+"),
]

for case_name, glyph_names, char_map, feature_code, text in CASES:
    font_path = f"{FONT_DIR}/{case_name}.ttf"
    build_font(glyph_names, char_map, feature_code, font_path)
    cli_result = run_length_string(shape_cli(font_path, text))
    py_result = run_length_string(shape_py(font_path, text)[0])
    print(f"{case_name}: input_len={len(text)}\n  hb-shape 14.2.1 : {cli_result}\n  uharfbuzz 15.0.0: {py_result}")
