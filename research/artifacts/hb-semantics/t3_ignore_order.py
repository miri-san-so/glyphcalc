"""Test 3: ignore rules (zero nested lookups) consume positions; first matching subtable/rule wins."""
import sys
import subprocess
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from hbtest import build_font, shape_cli, shape_py, glyph_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
GLYPHS = ["a", "b", "p", "q", "x", "y", "z"]
CMAP = {ord(name): name for name in ["a", "b", "p", "q"]}
HEADER = "languagesystem DFLT dflt;\n"

CASES = [
    ("t3a_ignore_then_sub", "lookup L { ignore sub q a'; sub a' by x; } L;", ["qaa", "aqa"]),
    ("t3b_ignore_self_context", "lookup L { ignore sub a' a; sub a' by x; } L;", ["aaa"]),
    ("t3c_ignore_two_glyph_input", "lookup L { ignore sub a' b'; sub b' by y; sub a' by x; } L;", ["abab", "bb"]),
    ("t3d_same_subtable_rule_order", "lookup L { sub a' b by x; sub a' by y; } L;", ["ab", "aa"]),
    ("t3e_same_subtable_rule_order_reversed", "lookup L { sub a' by y; sub a' b by x; } L;", ["ab", "aa"]),
    ("t3f_two_subtables_first_wins", "lookup L { sub a' by x; subtable; sub a' by y; } L;", ["aa"]),
    ("t3g_two_subtables_second_when_first_fails", "lookup L { sub a' b by x; subtable; sub a' by y; } L;", ["ab", "aa"]),
    ("t3h_ignore_in_first_subtable_blocks_second", "lookup L { ignore sub a' b; subtable; sub a' by y; } L;", ["ab", "aa"]),
]

for case_name, lookup_code, texts in CASES:
    font_path = f"{FONT_DIR}/{case_name}.ttf"
    feature_code = HEADER + lookup_code + "\nfeature rlig { lookup L; } rlig;"
    build_font(GLYPHS, CMAP, feature_code, font_path)
    dump = subprocess.run(["ttx", "-q", "-t", "GSUB", "-o", "-", font_path], capture_output=True, text=True).stdout
    formats = [line.strip() for line in dump.splitlines() if "ChainContextSubst index" in line]
    print(f"{case_name}: {lookup_code}\n  subtables: {formats}")
    for text in texts:
        print(f"  '{text}' -> 14.2.1: {glyph_string(shape_cli(font_path, text))} | 15.0.0: {glyph_string(shape_py(font_path, text)[0])}")
