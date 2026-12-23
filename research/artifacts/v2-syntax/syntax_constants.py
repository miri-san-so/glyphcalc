"""Shared strings and limits for the v2-syntax prototype (research/v2-syntax.md).

Everything that the oracle, the generator and the test runner must agree on lives here, so a
glyph name or a limit is never spelled twice.
"""

import os
import sys

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
GLYPHCALC_SOURCE_DIR = os.path.join(REPO_DIR, "glyphcalc", "src")
GLYPHCALC_TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
for import_dir in (GLYPHCALC_SOURCE_DIR, GLYPHCALC_TESTS_DIR):
    if import_dir not in sys.path:
        sys.path.insert(0, import_dir)

import constants  # noqa: E402  (glyphcalc/src/constants.py)

# Characters of the v2 additive grammar.
CHAR_POINT = constants.CHAR_PERIOD
SIGN_CHARS = constants.CHAR_HYPHEN + constants.CHAR_MINUS
ADDITIVE_OPERATOR_CHARS = constants.CHAR_PLUS + SIGN_CHARS
MULTIPLICATIVE_OPERATOR_CHARS = (constants.OPERATOR_CHARS[constants.OPERATOR_MUL]
                                 + constants.OPERATOR_CHARS[constants.OPERATOR_DIV])
ASCII_DIGITS = constants.DIGIT_CHARS
DIGIT_ANY_CHARS = constants.DIGIT_CHARS + constants.FULLWIDTH_DIGIT_CHARS

# Default prototype limits.
DEFAULT_FRACTION_DIGITS = 8          # F: fraction digits per + / - operand
DEFAULT_CHAIN_OPERANDS = 4           # M: operands per + / - chain
DEFAULT_ROD_COUNT = 169              # total rods of the + / - frame (D36 CoreText budget)
DEFAULT_MUL_DIGITS = constants.DEFAULT_MAX_DIGITS

# Feature switches of the oracle (each one is a separate decision in research/v2-syntax.md).
FEATURE_DECIMALS = "decimals"
FEATURE_NEGATIVE_FIRST = "negative_first"
FEATURE_CHAINS = "chains"
FEATURE_HYPHEN_GUARD = "hyphen_guard"
FEATURE_SIGN_GUARD = "sign_guard"
ALL_FEATURES = (FEATURE_DECIMALS, FEATURE_NEGATIVE_FIRST, FEATURE_CHAINS, FEATURE_HYPHEN_GUARD,
                FEATURE_SIGN_GUARD)

# Scratch and report locations.
SCRATCH_DIR = "/private/tmp/claude-501/s/017868631822/scratchpad/v2-syntax"
REPORTS_DIR = os.path.join(ARTIFACT_DIR, "reports")
NO_RESULT = None
