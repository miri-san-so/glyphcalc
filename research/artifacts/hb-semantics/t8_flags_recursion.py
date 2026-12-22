"""Test 8: lookup flags for variable-distance context, context lengths, and recursion depth."""
import sys
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
import hbtest
from hbtest import (build_font, shape_cli, shape_py, glyph_string, run_length_string, make_single_subtable,
                    make_chain_format3, make_lookup, build_font_programmatic)
from fontTools.ttLib.tables import otTables

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
GLYPHS = ["a", "b", "p", "q", "x", "y", "m", "n", "c"]
CMAP = {ord(name): name for name in ["a", "b", "p", "q", "m", "n", "c"]}
GDEF = "table GDEF { GlyphClassDef [a b p q x y c], , [m n], ; } GDEF;\n"
HEADER = "languagesystem DFLT dflt;\n" + GDEF


def run_case(case_name, feature_code, texts, glyphs=GLYPHS, cmap=CMAP):
    """Build a feaLib font and print shaping results for several texts with both HarfBuzz builds.

    Args:
        case_name: label / filename stem.
        feature_code: feaLib code (without the header).
        texts: strings to shape.
        glyphs: glyph names.
        cmap: codepoint -> glyph map.
    """
    try:
        path = f"{FONT_DIR}/{case_name}.ttf"
        build_font(glyphs, cmap, HEADER + feature_code, path)
        print(case_name)
        for text in texts:
            cli = run_length_string(shape_cli(path, text))
            failures_before = len(hbtest.SHAPE_FAILURES)
            py = run_length_string(shape_py(path, text)[0])
            flag = " [hb_shape_full FALSE]" if len(hbtest.SHAPE_FAILURES) > failures_before else ""
            short = text if len(text) < 24 else text[:6] + f"...({len(text)} chars)"
            print(f"  '{short}' -> 14.2.1: {cli[:90]} | 15.0.0{flag}: {py[:90]}")
    except Exception as error:
        print(f"  {case_name} failed: {error}")


# 8a IgnoreMarks: lookahead/backtrack skip an arbitrary number of marks.
run_case("t8a_ignoremarks_lookahead",
         "feature rlig { lookup L { lookupflag IgnoreMarks; sub a' b by x; } L; } rlig;",
         ["a" + "m" * 10 + "b", "a" + "m" * 1000 + "b", "a" + "m" * 50000 + "b", "a" + "m" * 5 + "p" + "b"])
run_case("t8a2_ignoremarks_backtrack",
         "feature rlig { lookup L { lookupflag IgnoreMarks; sub b a' by x; } L; } rlig;",
         ["b" + "m" * 1000 + "a"])
# 8b UseMarkFilteringSet: marks in the set are visible, other marks are skipped.
run_case("t8b_markfilteringset",
         "@VISIBLE = [m];\nfeature rlig { lookup L { lookupflag UseMarkFilteringSet @VISIBLE; sub a' m by x; } L; } rlig;",
         ["anm", "a" + "n" * 500 + "m", "anb", "am"])
# 8c Reclassification: base->mark substitution changes skipping in LATER lookups and in the SAME pass.
run_case("t8c_reclassify_later_lookup",
         "feature rlig { lookup TOMARK { sub a by m; } TOMARK; lookup L { lookupflag IgnoreMarks; sub p' q by x; } L; } rlig;",
         ["paaq", "pbq"])
run_case("t8c2_reclassify_same_pass",
         "feature rlig { lookup L { lookupflag IgnoreMarks; sub p a' by m; } L; } rlig;",
         ["paaaa"])
# 8c3: Mark glyphs keep their advance in HarfBuzz without GPOS? (check advances)
path = f"{FONT_DIR}/t8c2_reclassify_same_pass.ttf"
import subprocess
print("  advances of 'pmm' (marks by GDEF, no GPOS):",
      subprocess.run(["hb-shape", path, "--text=pmb"], capture_output=True, text=True).stdout.strip())

# 8d Context lengths: lookahead/backtrack longer than HB_MAX_CONTEXT_LENGTH (64)? input longer than 64?
for length in [63, 64, 65, 200]:
    run_case(f"t8d_lookahead_{length}",
             "feature rlig { sub a' " + " ".join(["[a b]"] * length) + " p by x; } rlig;",
             ["a" + "b" * length + "p", "a" + "b" * (length - 1) + "p"])
    run_case(f"t8d_backtrack_{length}",
             "feature rlig { sub p " + " ".join(["[a b]"] * length) + " a' by x; } rlig;",
             ["p" + "b" * length + "a"])
for length in [64, 65]:
    run_case(f"t8d_input_{length}",
             "lookup TOX { sub a by x; } TOX;\nfeature rlig { sub a' lookup TOX " + " ".join(["b'"] * (length - 1)) + "; } rlig;",
             ["a" + "b" * (length - 1)])
