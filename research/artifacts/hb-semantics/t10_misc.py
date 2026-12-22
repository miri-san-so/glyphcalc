"""Test 10: MarkAttachmentType skipping, deletion via empty multiple substitution, max_len overflow."""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
import hbtest
from hbtest import build_font, shape_cli, shape_py, run_length_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
GLYPHS = ["a", "b", "x", "m", "n", "eq", "slot"]
CMAP = {ord("a"): "a", ord("b"): "b", ord("m"): "m", ord("n"): "n", ord("="): "eq"}
HEADER = "languagesystem DFLT dflt;\ntable GDEF { GlyphClassDef [a b x eq slot], , [m n], ; } GDEF;\n"


def report(case_name, feature_code, texts):
    """Build and shape, printing both HarfBuzz versions and failure flags.

    Args:
        case_name: label.
        feature_code: feaLib code appended to HEADER.
        texts: strings to shape.
    """
    try:
        path = f"{FONT_DIR}/{case_name}.ttf"
        build_font(GLYPHS, CMAP, HEADER + feature_code, path)
        print(case_name)
        for text in texts:
            cli = run_length_string(shape_cli(path, text))
            failures_before = len(hbtest.SHAPE_FAILURES)
            py = run_length_string(shape_py(path, text)[0])
            flag = " [hb_shape_full FALSE]" if len(hbtest.SHAPE_FAILURES) > failures_before else ""
            print(f"  '{text[:12]}'(len {len(text)}) -> 14.2.1: {cli[:80]} | 15.0.0{flag}: {py[:80]}")
    except Exception as error:
        print(f"  {case_name} failed: {error}")


report("t10a_markattachmenttype",
       "markClass m <anchor 0 0> @MC1;\nmarkClass n <anchor 0 0> @MC2;\n"
       "feature rlig { lookup L { lookupflag MarkAttachmentType @MC1; sub a' m by x; } L; } rlig;",
       ["anm", "annnnm", "am", "anb"])
report("t10b_delete_with_null", "feature rlig { sub m by NULL; } rlig;", ["amamb"])
slots = " ".join(["slot"] * 40000)
report("t10c_max_len_overflow", f"feature rlig {{ sub eq by eq {slots}; }} rlig;", ["a=", "a=b="])
