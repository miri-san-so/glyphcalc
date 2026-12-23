"""Shared constants of the HarfBuzz version matrix test (build scripts and test_hb_versions.py)."""

import os

HB_VERSIONS_DIR = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.join(HB_VERSIONS_DIR, "build")
BIN_DIR = os.path.join(BUILD_DIR, "bin")
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
BINARY_PREFIX = "hbshape-"
OLD_BUDGET_LAST_VERSION = (2, 7)          # HarfBuzz <= 2.7.x: 8x byte budget, one op per check
OLD_BUDGET_FACTOR = 8
NEW_BUDGET_FACTOR = 64
MIN_BUDGET = 16384
MAX_BUDGET = 0x3FFFFFFF
BUDGET_LIMIT_PERCENT = 25.0

ENV_SAN_REPORT = "HB_SAN_REPORT"
ENV_SAN_UNLIMITED = "HB_SAN_UNLIMITED"
SAN_PREFIX = "SAN "
SAN_GSUB_MARKER = "GSUB"
SAN_PROBE_TEXT = "1+2="
VERSION_PREFIX = "VERSION\t"
ARABIC_SCRIPT = "Arab"
ARABIC_LANGUAGE = "ar"

HEX_JOIN = " "
GLYPH_SEPARATOR = "|"
CLUSTER_SEPARATOR = "="
STATUS_OK = "1"

RESULT_PASS = "PASS"
RESULT_FAIL = "FAIL"
RESULT_SKIPPED = "SKIPPED"
REPORT_NAME = "hb-versions.json"

PACKED_SUITE = "packed"
PACKED_REPETITIONS = (1, 2, 3, 5, 10, 47, 100, 400)
PACKED_MAX_CHARS = 24000                  # cap on one packed line (long operands use fewer repetitions)
PACKED_LONG_DIGITS = 40
PACKED_UNITS = ("1+1= ", "7-9= ", "9+9=x", "6\u00d77= ", "85\u00f74= ", "12+30= 7-9= ", "1\u00d71= ",
                "512*512= ",
                # v2 syntax (D-SYNTAX): decimals, a negative first operand, chains of M = 4 operands.
                "1.5+2.25= ", "-3+5= ", "0.5-0.5= ", "1-2+3-4= ", "-1.25+0.5\u22122+9.99999999= ")
PACKED_MIXED_UNITS = ("total: 12+30= ok ", "a 7-9= b 6\u00d77= c ", "x1+1=y 85\u00f74= z ")
PACKED_TRIM_CHARS = 300
# HarfBuzz 2.x caps the output buffer at max(32 x input length, 8192) glyphs (64 and 16384 from 3.0).
# A packed line that grows past it shows no result at all on 2.x: fail-closed, the documented D38
# platform limit. The packed check accepts exactly that (a fully blank line whose HarfBuzz 15 output
# is over the 2.x cap); anything partial or WRONG, or any line under the cap that is not fully
# correct, still fails.
HB2_BUFFER_LAST_VERSION = (2, 99)
HB2_MAX_LEN_FACTOR = 32
HB2_MAX_LEN_MIN = 8192
# Multiplication grid units (D43): the HarfBuzz 12-15.1 peak (9 x a B of about 255/(N+1) digits,
# where the buffer passes ~255 glyphs) and the full N x N grid, at most this many per line.
PACKED_GRID_PEAK_GLYPHS = 255
PACKED_GRID_MAX_REPETITIONS = 47
PACKED_RECURSION_LIMIT = 20000

# Backwards-typed expressions (D41): in a right-to-left-script LTR run HarfBuzz <= 2.7 reverses the
# glyphs, so these read as `12+99=` etc. to the font. None of them is an expression. (No Latin
# letters: a browser gives a letter its own Latin run, and HarfBuzz shapes a script=Arab LTR run
# that contains letters in RTL order on every version, a run no browser produces.)
ARABIC_REVERSED_LINES = (" =99+21 ", " =1+1 ", "=1+1", " =03+21 ", " =5-3 ", " =7\u00d76 ", " =4\u00f771 ",
                         " =1+1 =2+2", " =999+1 ", " =9-01 ")
