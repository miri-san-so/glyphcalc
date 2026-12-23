"""Constants of the v3 `=?` prototype (research/artifacts/v3/qmark)."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "glyphcalc", "src")
TESTS_DIR = os.path.join(REPO_ROOT, "glyphcalc", "tests")
MAIN_REPO_TESTS_DIR = "/Users/miri/Desktop/apps/font-calculator/glyphcalc/tests"
HB_BIN_TEMPLATE = os.path.join(MAIN_REPO_TESTS_DIR, "hb_versions", "build", "bin", "hbshape-{version}")
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
BUILD_DIR = os.path.join(HERE, "build")
RESULTS_DIR = os.path.join(HERE, "results")
BASELINE_DIR = os.path.join(BUILD_DIR, "baseline")
QMARK_DIR = os.path.join(BUILD_DIR, "qmark")
SCRATCH_DIR = "/private/tmp/claude-501/s/017868631822/scratchpad/qmark"

for path in (SRC_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

# New glyph and lookup.
GLYPH_EQ_SHOWN = "eqShown"
LOOKUP_REVEAL_EQ = "REVEAL_EQ"
GLYPH_QUESTION = "question"
QUESTION_OFFSET = 600
QMARK_ADVANCE = 1200
DISPLAY_EQ_QMARK = "=?"
DISPLAY_EQ_PLAIN = "="
# Sentinel appended to the display of `=?` glyphs by the checkers, so the text can be both
# compared with the oracle (sentinel stripped) and inspected for the marker.
QMARK_SENTINEL = "\ue000"
DISPLAY_EQ_SENTINEL = "=" + QMARK_SENTINEL
# Glyphs that mean "recognised expression, not finished" (all draw as `=?`).
EQ_STATE_GLYPHS_FIXED = ("eqAT", "eqDT", "eqA", "eqS", "eqX", "eqDone")
EQ_DIVISION_FAMILY_PREFIX = "eqD"
BASE_FONT_STYLES = {"Regular": "loose", "Strict": "strict"}
FONT_NAME_TEMPLATE = "GlyphCalc-{style}"
LOOKUP_FLAG_REVEAL_EQ = "IgnoreLigatures"

# Per-expression outcomes (check_lines / abort sweep).
EQ_STATE_SIGNAL = "no_result_with_qmark"
EQ_STATE_BARE = "no_result_bare_equal"
EQ_STATE_SHOWN_OK = "result_with_plain_equal"
EQ_STATE_SHOWN_QMARK = "result_but_qmark"
EQ_STATE_SHOWN_NO_RESULT = "plain_equal_without_result_after_state"
OUTCOME_CORRECT = "correct"
OUTCOME_NO_RESULT = "no_result"
OUTCOME_PARTIAL = "partial"
OUTCOME_WRONG = "WRONG"
# Reasons of a `=?` in normal shaping.
REASON_VALID = "valid_expression_in_limits"
REASON_OVER_WIDTH = "operand_over_width_limit"
REASON_DIV_B = "division_B_not_one_digit"
REASON_GUARD = "guard_or_boundary_rejected"
REASON_UNMATCHED = "no_candidate_found"
