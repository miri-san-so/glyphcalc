"""Test 4: inline class->class single substitution in chain rules; Type 2 multiple substitution with K glyphs."""
import sys
import subprocess
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from hbtest import build_font, shape_cli, shape_py, glyph_string, run_length_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
DIGITS = [f"d{digit}" for digit in range(10)]
TAGGED = [f"t{digit}" for digit in range(10)]
GLYPHS = DIGITS + TAGGED + ["eq", "slot", "p", "space"]
CMAP = {**{ord(str(digit)): f"d{digit}" for digit in range(10)}, ord("="): "eq", ord("p"): "p", ord(" "): "space"}
HEADER = "languagesystem DFLT dflt;\n@DIG = [" + " ".join(DIGITS) + "];\n@TAG = [" + " ".join(TAGGED) + "];\n"

# 4a: class -> class inline single substitution inside a chain rule.
font_path = f"{FONT_DIR}/t4a_class_to_class.ttf"
build_font(GLYPHS, CMAP, HEADER + "feature rlig { sub p @DIG' by @TAG; sub @TAG @DIG' by @TAG; } rlig;", font_path)
print("t4a class->class in chain:", glyph_string(shape_cli(font_path, "p0123456789 5")))

for slot_count in [21, 101, 1001, 5000, 20000]:
    slot_list = " ".join(["slot"] * slot_count)
    # 4b standalone multiple substitution
    standalone_path = f"{FONT_DIR}/t4b_multiple_{slot_count}.ttf"
    build_font(GLYPHS, CMAP, HEADER + f"feature rlig {{ sub eq by eq {slot_list}; }} rlig;", standalone_path)
    # 4c contextual multiple substitution (feaLib: sub prefix glyph' by sequence)
    contextual_path = f"{FONT_DIR}/t4c_ctx_multiple_{slot_count}.ttf"
    build_font(GLYPHS, CMAP, HEADER + f"feature rlig {{ sub @DIG eq' by eq {slot_list}; }} rlig;", contextual_path)
    for label, path in [("standalone", standalone_path), ("contextual", contextual_path)]:
        for text in ["12=", "=", "1=2="]:
            shaped = shape_cli(path, text)
            clusters = sorted(set(cluster for name, cluster in shaped if name == "slot"))
            shaped_py = shape_py(path, text)[0]
            print(f"K={slot_count} {label} '{text}': 14.2.1 -> {run_length_string(shaped)} slot clusters={clusters}"
                  f" | 15.0.0 len={len(shaped_py)}")
