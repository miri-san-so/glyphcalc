"""Capture plan_layout's arguments from a default register build_inventory (scratch)."""
import pickle
import sys

sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/src")
import constants
import build_font
import glyph_blocks
import glyph_inventory

captured = {}
original = glyph_blocks.plan_layout


def capture(names, categories, protected=(), junctions=()):
    """Record the arguments and plan as usual."""
    captured.update(names=list(names), categories=dict(categories), protected=list(protected), junctions=list(junctions))
    return original(names, categories, protected, junctions)


glyph_blocks.plan_layout = capture
constants.KDIV_GRID_STATE["mode"] = constants.DEFAULT_DIV_GRID
constants.MUL_GRID_STATE["mode"] = constants.DEFAULT_MUL_GRID
constants.MUL_GRID_STATE["order"] = build_font.load_mul_order(constants.DEFAULT_MUL_ORDER_PATH)
constants.MUL_GRID_STATE["digits"] = constants.DEFAULT_MAX_DIGITS
specs = glyph_inventory.build_inventory(constants.DEFAULT_MAX_DIGITS, tier1_digits=constants.DEFAULT_TIER1_DIGITS,
                                        qmark=constants.DEFAULT_QMARK_STYLE, div_digits=constants.DEFAULT_DIV_DIGITS,
                                        div_trim=constants.DEFAULT_DIV_TRIM)
print(len(specs), len(captured["names"]), len(captured["protected"]), len(captured["junctions"]))
pickle.dump(captured, open("layout-args.pkl", "wb"))
