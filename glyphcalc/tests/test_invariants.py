#!/usr/bin/env python3
"""Fast structural test of the `docs/invariants.md` invariants on every built font (fontTools only).

Usage:
    python3 tests/test_invariants.py [--skip-sanitizer] [--tiers-dir DIR] [--report PATH]

For each font (Regular, Strict, LCD), read from fonts/*.ttf AND from the WOFF2 decoded back to
sfnt tables, it checks the invariants that were previously guarded only indirectly (the
sanitizer percentage, the end-to-end tests) or not at all:

  1. Feature registration (D25, D39, RT4-C): exactly `rlig` (every computing lookup) and the
     display features of constants.DISPLAY_FEATURES (an explicit allow-list: `ss01` holds only
     BEADS, `ss02` only REMFORM_JOIN and REMFORM_SPLIT (D55), `smcp`/`pcap` only CAPS_LOWER,
     `c2sc`/`c2pc` only CAPS_UPPER), none of them in rlig, nothing else. The caps lookups map letters
     to letters and nothing else. The ss02 lookups read and write hidden result glyphs only and run
     after ZEROS and before SEAL (a ligature is not atomic under a HarfBuzz >= 12 abort, so it must
     never touch a visible glyph): JOIN joins exactly the hidden division point and fraction glyphs
     of every (divisor, remainder) pair, as the test oracle's own number theory writes them, into the
     hidden ligature of that remainder; SPLIT turns that ligature into hRem and the remainder digit.
  0d. Multi-digit division builds only (v3 item 2.1, research/v3-div-v2.md): the font (its kdT glyphs) and
     its display map agree on K. Such a build is then checked against its own lookup list
     (constants.top_level_lookups(K)), display lookups (KDIV_FORM joins ss02), inventory (the grid's final
     result glyphs inside the hidden / sealed / visible families), pending glyphs (the barred 0 and 9 are
     D50 blocks; the cut marker's sealed form draws its own three squares, the empty one draws nothing),
     GDEF sets and wildcard classes; a default build gets exactly main's checks. A v4 serial build (D68,
     research/v4-div-serial.md; display map key div_path) is checked the same way against div_serial: the font
     (its kdEqT{b} glyphs, b = 2..20, and the completion tokens) and its map agree on the serial path; each serial
     pass has its documented type, flag and mark filtering set; GDEF and the long reads follow div_serial.
  2. Lookup order (D26, D33, D34): the top-level lookups are the lookups the features reference;
     in index order they equal constants.TOP_LEVEL_LOOKUPS (plus REVEAL_EQ after REVEAL for a v3 qmark build,
     checked by 0q against its display map); GLUE is the first lookup of rlig; SEAL is
     the last forward (Type 1/2/6) pass and only REVEAL (Type 8) and CLOSURE (Type 3) follow it; each
     top-level lookup has the documented inner type and lookup flag; CLOSURE maps zero to
     [zero, every other glyph].
  3. Tables (D16, D27, RT4-C): no morx / mort / kerx; no COLR/CPAL in Regular and Strict; COLR in
     LCD with exactly the layer count of the build statistics; vhea + vmtx present (C-7).
  4. Internal glyphs have advance width 0 (D33). Internal = a glyph that is not a typed character
     (not in the cmap) and displays as nothing or as the unfinished marker in the glyph inventory
     (hidden states, grid cells, padding, `bq`, `dead`). The visible-width state glyphs that look
     like what was typed (aT/aV digits, chain tags and confirmed digits, opV_*, oV*, spG/spD, ...) and the
     visible results keep their width, and every glyph's advance must equal the inventory's. The same
     holds for the vertical advance (vmtx, RT4-C C-7): 0 for internal glyphs, 1 em for every glyph with
     a width.
  4b. PDF export names (RT4-C C-1): every glyph the cmap does not reach is named
     `uniXXXX.<internal name>` in the shipped post table, XXXX = the typed character for a state
     glyph of a typed character and U+0020 for everything else; no result glyph names a digit.
  5. Wildcard glyph-ID ranges (RT2): every class used as a repeated wildcard in a long
     fixed-distance read (WILD_1..WILD_M of FETCH_t, LAYOUT_DIV, WILD_FILL_*, WILD_CSA, WILD_READ of a grid
     build; MRW_LOAD, MUL_LOAD_A's wildcard, of a register build, D67) and the REVEAL/SEAL classes is resolved from the generated build/<font>.fea, mapped to glyph IDs of the
     built font, and counted in maximal runs of consecutive IDs. The documented design is "one or
     two contiguous ID ranges" (research/v2-multiply.md; glyph_inventory layout comments). The same
     glyph set must also exist as a coverage table in the compiled GSUB (that is what the HarfBuzz
     sanitizer walks), and its range count is taken from the font itself.
  6. GDEF (D38, D43, v2 syntax): the ligature class is exactly the read chain operands (dH*, ptH, padH),
     bq and the bx* row heads (a register build, D67: and the used-up B digits mBd*); the
     mark class is exactly the combining-mark glyph and the grid's blank upper cells and carry-save
     body cells (a register build: the register's zero cell mZ); everything else except .notdef is base. Compared with the generator's sets and with
     an independent name-pattern derivation.
  7. Strict (D41): an empty ScriptRecord (no features, no required feature, no language systems)
     for every constants.RTL_SCRIPT_TAGS; Regular and LCD have none of those script tags.
  8. LCD shapes like Regular: GSUB, GDEF and cmap tables are byte-identical.
  9. Sanitizer budget: the existing measure_sanitizer_budget.find_drop_point logic (aliased lookup
     walks until HarfBuzz drops the GSUB); the bound 100 / walks that fit must be under 25%.
 10. Per top-level lookup subtable count, lookup flag and type, and the total GSUB size, are
     reported (the only assertion is the static subtable count against the sanitizer cap).
 11. A tiny shaping sanity sample (` 129+871=` shows res1 res0 res0 res0) so that a structurally
     fine but broken font cannot pass.

Every check prints PASS or FAIL with its numbers; the exit status is 1 if any check FAILed. The
report is written to tests/reports/invariants.json (--report overrides).

Tiered rods (D56, the default since v3.0; W1 is read from the build's stats): the top-level lookup list is
constants.TIERED_TOP_LEVEL_LOOKUPS (EXPAND Type 2, UNHIDE Type 1, FETCH_1L..FETCH_ML Type 8 with
IgnoreLigatures, between FETCH_M and NORMALIZE), and the GDEF ligature class also holds the short tier's
hidden operands hd{t}*, hpt{t}, hpad{t}. A single-frame build (W1 None, `--tier1-digits 0`) is held to
constants.CHAIN_TOP_LEVEL_LOOKUPS and the v2 ligature class.

--tiers-dir DIR checks the variant builds GlyphCalcTiers-<style> in DIR instead (`build_font.py --variant-name
Tiers --output-dir DIR [--tier1-digits W1]`; the styles present, check 8 only when LCD is built too).
GLYPHCALC_TIERS_DIR has the same effect.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

import build_font  # noqa: E402
import div_grid  # noqa: E402
import div_serial  # noqa: E402
import glyph_inventory as inventory  # noqa: E402
import gsub_program  # noqa: E402
import mul_register  # noqa: E402
import measure_sanitizer_budget as sanitizer_budget  # noqa: E402

from fontTools.ttLib import TTFont  # noqa: E402

REPORT_PATH = os.path.join(constants.REPORTS_DIR, "invariants.json")
HB_VERSIONS_REPORT_PATH = os.path.join(constants.REPORTS_DIR, "hb-versions.json")
SOURCE_TTF = "ttf"
SOURCE_WOFF2 = "woff2"
SOURCES = (SOURCE_TTF, SOURCE_WOFF2)
STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT, constants.STYLE_LCD)
STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
SANITIZER_LIMIT_PERCENT = 25.0
FORBIDDEN_TABLES = ("morx", "mort", "kerx")
COLOR_TABLES = ("COLR", "CPAL")
TABLE_GSUB = "GSUB"
TABLE_GDEF = "GDEF"
TABLE_CMAP = "cmap"
TABLE_HMTX = "hmtx"
# Tables whose raw bytes must survive the WOFF2 round trip unchanged (glyf/loca/hmtx are
# transformed by WOFF2 and re-encoded, so they are compared at the glyph-metric level instead).
WOFF2_BYTE_IDENTICAL_TABLES = (TABLE_GSUB, TABLE_GDEF, TABLE_CMAP, "COLR", "CPAL")
LCD_IDENTICAL_TABLES = (TABLE_GSUB, TABLE_GDEF, TABLE_CMAP)
TYPE_EXTENSION = constants.EXTENSION_LOOKUP_TYPE
TYPE_CHAIN_CONTEXT = 6
FORWARD_TYPES = (1, 2, 6)
FLAG_IGNORE_LIGATURES = 0x0004
FLAG_IGNORE_MARKS = 0x0008
# Inner (Extension-wrapped) lookup type of every top-level lookup (gsub_program docstring).
EXPECTED_INNER_TYPES = {
    constants.LOOKUP_GLUE: 6, constants.LOOKUP_TAG: 8, constants.LOOKUP_CONFIRM: 6, constants.LOOKUP_PAD: 2,
    constants.LOOKUP_PAD_OPERANDS: 6, constants.LOOKUP_COPY_A: 6, constants.LOOKUP_NORMALIZE: 8,
    constants.LOOKUP_MUL_FILL_A0: 8, constants.LOOKUP_MUL_FILL_A: 8, constants.LOOKUP_MUL_CSA: 8,
    # MUL_CARRY only exists in a `--mul-grid csa` build (v3.3's grid); the shipped ripple grid has none (v3.4).
    constants.LOOKUP_MUL_CARRY: 8, constants.LOOKUP_MUL_READ: 8, constants.LOOKUP_LOCAL: 6,
    constants.LOOKUP_RIPPLE: 8, constants.LOOKUP_REMAINDER: 6, constants.LOOKUP_ZEROS: 6,
    constants.LOOKUP_SEAL: 6, constants.LOOKUP_REVEAL: 8, constants.LOOKUP_BEADS: 1,
    constants.LOOKUP_CAPS_LOWER: 1, constants.LOOKUP_CAPS_UPPER: 1, constants.LOOKUP_CLOSURE: 3,
    constants.LOOKUP_REMAINDER_FORM_JOIN: 4, constants.LOOKUP_REMAINDER_FORM_SPLIT: 2,
}
EXPECTED_INNER_TYPES.update({name: 8 for name in constants.LOOKUP_FETCH_PASSES})
# Tiered builds (D56): EXPAND inserts the long frame, UNHIDE restores the operands.
EXPECTED_INNER_TYPES.update({constants.LOOKUP_EXPAND: 2, constants.LOOKUP_UNHIDE: 1})
EXPECTED_INNER_TYPES.update({name: 8 for name in constants.LOOKUP_FETCH_LONG_PASSES})
# `=?` builds (v3 item 2.8, D57; the default since v3.0, not a `--qmark off` build).
EXPECTED_INNER_TYPES[constants.LOOKUP_REVEAL_EQ] = 8
# Register builds (v4, D67, research/v4-mul-register.md): LOAD_A, ACC_p and READ are Type 8, B_OPEN Type 1,
# SHIFT_p and XB_p Type 6 (format 2, checked by the builder).
EXPECTED_INNER_TYPES.update({name: 8 for name in constants.mul_register_lookups(constants.DEFAULT_MAX_DIGITS)})
EXPECTED_INNER_TYPES.update({name: 6 for name in constants.mul_register_forward_lookups(constants.DEFAULT_MAX_DIGITS)})
EXPECTED_INNER_TYPES[constants.LOOKUP_MULR_B_OPEN] = 1
# Multi-digit division builds only (main's fonts have none of these lookups): every grid pass is Type 8
# except the context-free EXPAND; KDIV_FORM (ss02) is Type 1.
EXPECTED_INNER_TYPES.update({name: 8 for name in constants.KDIV_GRID_LOOKUPS})
EXPECTED_INNER_TYPES[constants.LOOKUP_KDIV_EXPAND] = 2
EXPECTED_INNER_TYPES[constants.LOOKUP_KDIV_FORM] = 1
# speed-copy (research/speed-copy.md): the forward pass that makes the null slots before KDIV_COPY (no flag).
EXPECTED_INNER_TYPES[constants.LOOKUP_KDIV_NULLS] = 6
# v4 serial division builds only (D68, research/v4-div-serial.md): the type of each serial pass by its name prefix
# (div_serial: the reads and ripples run right to left, the slides, commits and snapshots call nested lookups, KS_DELX
# and KS_DELM delete).
SERIAL_INNER_TYPES = {
    constants.LOOKUP_SERIAL_LOADB: 8, constants.LOOKUP_SERIAL_LOADA: 8, constants.LOOKUP_SERIAL_DELX: 2,
    constants.LOOKUP_SERIAL_NLOAD: 8, constants.LOOKUP_SERIAL_SLIDE: 6, constants.LOOKUP_SERIAL_RIPPLE: 8,
    constants.LOOKUP_SERIAL_COMMIT: 6, constants.LOOKUP_SERIAL_SNAP: 6, constants.LOOKUP_SERIAL_LZ: 6,
    constants.LOOKUP_SERIAL_FIN: 6, constants.LOOKUP_SERIAL_EQ: 8, constants.LOOKUP_SERIAL_DECIDE: 6,
    constants.LOOKUP_SERIAL_STATUS: 8, constants.LOOKUP_SERIAL_SHOW: 8, constants.LOOKUP_SERIAL_DELM: 2,
}
TABLE_VHEA = "vhea"
TABLE_VMTX = "vmtx"
VERTICAL_TABLES = (TABLE_VHEA, TABLE_VMTX)
CAPS_LOOKUPS = (constants.LOOKUP_CAPS_LOWER, constants.LOOKUP_CAPS_UPPER)
# Lookup flags: FETCH_1..FETCH_M (operands already read are ligatures, v2 syntax) and SEAL hide the
# GDEF ligatures (D38); the two grid views also hide marks (D43). Every other top-level lookup has no flag.
EXPECTED_LOOKUP_FLAGS = {
    constants.LOOKUP_SEAL: FLAG_IGNORE_LIGATURES,
    constants.LOOKUP_MUL_FILL_A0: FLAG_IGNORE_LIGATURES | FLAG_IGNORE_MARKS,
    constants.LOOKUP_MUL_READ: FLAG_IGNORE_LIGATURES | FLAG_IGNORE_MARKS,
}
EXPECTED_LOOKUP_FLAGS.update({name: FLAG_IGNORE_LIGATURES for name in constants.LOOKUP_FETCH_PASSES})
EXPECTED_LOOKUP_FLAGS.update({name: FLAG_IGNORE_LIGATURES for name in constants.LOOKUP_FETCH_LONG_PASSES})
EXPECTED_LOOKUP_FLAGS[constants.LOOKUP_REVEAL_EQ] = FLAG_IGNORE_LIGATURES   # `=?` builds (skips bq)
# Register builds (D67): LOAD_A and every XB_p use the grid view (B's ligatures and mZ hidden).
EXPECTED_LOOKUP_FLAGS[constants.LOOKUP_MULR_LOAD_A] = FLAG_IGNORE_LIGATURES | FLAG_IGNORE_MARKS
EXPECTED_LOOKUP_FLAGS.update({constants.MULR_XB_TEMPLATE.format(place=place): FLAG_IGNORE_LIGATURES | FLAG_IGNORE_MARKS
                              for place in constants.mul_register_places(constants.DEFAULT_MAX_DIGITS)})
# Multi-digit division builds only: FILL_B hides the null slots (marks); the read and comparison views hide
# the ligatures and show only the marks of their mark filtering set (research/v3-div-v2.md section 1.5).
FLAG_USE_MARK_FILTERING_SET = 0x0010
FLAG_GRID_VIEW = FLAG_IGNORE_LIGATURES | FLAG_USE_MARK_FILTERING_SET
EXPECTED_LOOKUP_FLAGS[constants.LOOKUP_KDIV_FILL_B] = FLAG_IGNORE_MARKS
EXPECTED_LOOKUP_FLAGS.update({name: FLAG_GRID_VIEW for name in constants.KDIV_GRID_LOOKUPS
                              if name not in (constants.LOOKUP_KDIV_COPY, constants.LOOKUP_KDIV_EXPAND,
                                              constants.LOOKUP_KDIV_FILL_B, constants.LOOKUP_KDIV_CASCADE)})
# v4 serial division builds only (D68): the walk ignores marks (the snapshot groups, point and marker); KS_LOADA
# also ignores ligatures (B digits, raw cells, zero slots); a snapshot pass sees only its phase's holders; the
# comparison passes ignore ligatures (the slots) and see the comparison cells; KS_STATUS sees the slots too.
FLAG_SERIAL_COMPARE = FLAG_IGNORE_LIGATURES | FLAG_USE_MARK_FILTERING_SET
SERIAL_LOOKUP_FLAGS = {
    constants.LOOKUP_SERIAL_LOADB: FLAG_IGNORE_MARKS, constants.LOOKUP_SERIAL_LOADA: FLAG_IGNORE_MARKS | FLAG_IGNORE_LIGATURES,
    constants.LOOKUP_SERIAL_DELX: 0, constants.LOOKUP_SERIAL_NLOAD: FLAG_IGNORE_MARKS,
    constants.LOOKUP_SERIAL_SLIDE: FLAG_IGNORE_MARKS, constants.LOOKUP_SERIAL_RIPPLE: FLAG_IGNORE_MARKS,
    constants.LOOKUP_SERIAL_COMMIT: FLAG_IGNORE_MARKS, constants.LOOKUP_SERIAL_SNAP: FLAG_USE_MARK_FILTERING_SET,
    constants.LOOKUP_SERIAL_LZ: FLAG_IGNORE_MARKS, constants.LOOKUP_SERIAL_FIN: FLAG_IGNORE_MARKS,
    constants.LOOKUP_SERIAL_EQ: FLAG_SERIAL_COMPARE, constants.LOOKUP_SERIAL_DECIDE: FLAG_SERIAL_COMPARE,
    constants.LOOKUP_SERIAL_STATUS: FLAG_USE_MARK_FILTERING_SET, constants.LOOKUP_SERIAL_SHOW: 0,
    constants.LOOKUP_SERIAL_DELM: 0,
}
SERIAL_PASS_PATTERN = re.compile(r"^(KS_[A-Z]+?)(\d+(_\d+)?)?$")
for serial_name in constants.serial_lookups():
    serial_prefix = SERIAL_PASS_PATTERN.match(serial_name).group(1)
    EXPECTED_INNER_TYPES[serial_name] = SERIAL_INNER_TYPES[serial_prefix]
    if SERIAL_LOOKUP_FLAGS[serial_prefix]:
        EXPECTED_LOOKUP_FLAGS[serial_name] = SERIAL_LOOKUP_FLAGS[serial_prefix]
# Independent name patterns of the serial glyphs (div_serial naming): the token, the '=' tags, a snapshot holder of
# phase j, and the comparison view's cells (remainder cells kdc, summaries kdSb / kdSn / kdSz / kdS1..8, decisions).
SERIAL_TOKEN_PATTERN = re.compile(r"^kstk\d+$")
SERIAL_EQ_TAG_PATTERN = re.compile(r"^kdEqT(\d+)$")
SERIAL_HOLDER_PATTERN = re.compile(r"^kshd[23]_(\d)_\d$")
SERIAL_COMPARE_PATTERN = re.compile(r"^(kdc\d_[01]|kdS(b|n|z|\d)|kdD(ev\d|evZ|pre|post))$")
# GDEF of a serial build: B digits, raw / loaded cells, zero slots, quotient and fraction slots and the two blank
# result positions are ligatures; holders, comparison cells, point, marker and 'r' positions are marks.
SERIAL_LIGATURE_NAME_PATTERN = re.compile(r"^(kdF\d|kdFz|kdV(\d|z)|ksX|ksxb\d|ksZR?|ksqs\d[01]|kdfd\d[HPBC]|kspb|kspr)$")
SERIAL_MARK_NAME_PATTERN = re.compile(r"^(kshd[23]_\d_\d|kdc\d_[01]|kdS(b|n|z|\d)|kdD(ev\d|evZ|pre|post)|ksP|ksM|ksR)$")
# The serial long reads (div_serial) and their glyph-ID ranges, MEASURED on the v4-div build: the machine glyphs
# sit in the free HarfBuzz digest blocks (51..63 and 2..7 of each 4,096 IDs), so a class of them is one range per
# block run; the front-end glyphs (B digits, '=' forms) fill the IDs in between. The sanitizer cost of the reads is
# measured directly (check 9: 8 walks).
SERIAL_WILDCARD_MAX_RANGES = {
    "KS_ANYB": 6,       # KS_LOADB, 22 glyphs: B digits, '=' forms, tokens, raw cells
    "KS_ANYA": 7,       # KS_LOADA, 22 glyphs: A digits, the operator, '=' forms, tokens, integer queue
    "KS_KC": 1,         # KS_EQ{s} (up to 31 glyphs), KS_DECIDE, KS_STATUS: the comparison cells
    "KS_SLOTANY": 2,    # KS_STATUS: quotient and fraction slots
}
SERIAL_WILDCARD_MAX_RANGES.update({f"KS_SNAPANY{phase}": 7 for phase in range(constants.SERIAL_FRACTION_PLACES + 1)})
# Mark filtering set of each grid view: only the null slot (QREAD, FREAD) or the null slot and the final-row
# cell states (RREAD and the comparison passes).
KDIV_VIEW_NULL_ONLY = (constants.LOOKUP_KDIV_QREAD, constants.LOOKUP_KDIV_FREAD)
KDIV_GRID_PREFIX = "kd"
KDIV_B_TAG_PATTERN = re.compile(r"^kdT\d_(\d+)$")
# Wildcard classes of the long fixed-distance reads and the maximum number of contiguous
# glyph-ID ranges each may occupy. "one or two contiguous ID ranges" is the documented design
# (research/v2-multiply.md, glyph_inventory layout block); the one-range entries are the ones the
# layout comments promise as a single range, LAYOUT_DIV is documented as two ranges.
MAX_DOCUMENTED_RANGES = 2
# WILD_READ (MUL_READ's wildcard, D43) is 3 ranges in the shipped build ([591-601], [629-630],
# [1131-1533]); D45 amends its bound to 3 after measuring sanitizer use at 2.5% (HarfBuzz 15) and
# 6.38% worst (HarfBuzz 2.6.4). The v2 syntax layout puts it back to 2 ranges, so the bound is
# tightened back to the documented 2: any fragmentation beyond that fails again.
WILD_READ_MAX_RANGES = MAX_DOCUMENTED_RANGES
WILDCARD_MAX_RANGES = {
    # FETCH_t of a + - chain: [frame, operators 1..t-1] + [operand t] (glyph_inventory layout block).
    "WILD_1": MAX_DOCUMENTED_RANGES,
    "WILD_2": MAX_DOCUMENTED_RANGES,
    "WILD_3": MAX_DOCUMENTED_RANGES,
    "WILD_4": MAX_DOCUMENTED_RANGES,
    "LAYOUT_DIV": 2,
    "WILD_FILL_A0": MAX_DOCUMENTED_RANGES,
    "WILD_FILL_A": 1,
    "WILD_CSA": 1,
    "WILD_READ": WILD_READ_MAX_RANGES,
    "HIDDEN_FINAL": 1,
    "SEALED_DIGIT": 1,
    "VISIBLE_FINAL": 1,
}
# The grid's wildcards (D43) exist in a ripple or csa build only; a register build (D67) has one long read,
# MUL_LOAD_A's wildcard (pad, aV*, opV_x, mBL, mBLT, eqX), laid out as one range (glyph_inventory).
GRID_WILDCARDS = ("WILD_FILL_A0", "WILD_FILL_A", "WILD_CSA", "WILD_READ")
REGISTER_WILDCARD_MAX_RANGES = {mul_register.CLASS_LOAD_WILD: 1}
# Multi-digit division builds only: the grid's long reads (measured at K = 2: 1 or 2 ranges each).
KDIV_WILDCARD_MAX_RANGES = {
    "WILD_KCOPY": MAX_DOCUMENTED_RANGES,
    "WILD_KFILLB": 1,
    "WILD_KFILLB_B": MAX_DOCUMENTED_RANGES,
    "WILD_KCASC": 1,
    "WILD_KQREAD": MAX_DOCUMENTED_RANGES,
    "WILD_KRREAD": MAX_DOCUMENTED_RANGES,
    "WILD_KFREAD": MAX_DOCUMENTED_RANGES,
}
# v3.1 (the v3-compact trims, research/v3-compact.md): the 100 filled c_0 glyphs (kdvzf{d}_{b}) follow the grid
# block at the end of the inventory, so FILL_B's two wildcards gain one range each (MEASURED on the v3.1 build: 2
# and 3). The sanitizer cost is measured directly (measure_sanitizer_budget: 8 walks).
KDIV_TRIM_WILDCARD_MAX_RANGES = {
    "WILD_KFILLB": MAX_DOCUMENTED_RANGES,
    "WILD_KFILLB_B": MAX_DOCUMENTED_RANGES + 1,
    # speed-copy (research/speed-copy.md): KDIV_COPY's wildcard plus kdnull, a third range (KDIV_NULLS, KDIV_COPY).
    constants.KDIV_CLASS_WILD_NULL: MAX_DOCUMENTED_RANGES + 1,
}
# speed-dummy (research/speed-dummy.md, the shared grid of research/grid-a.md): the dummy top cells (kd2x, kd2xF),
# then a 2-digit divisor's operators, slots and copied digits (kd2Op_*, kd2slot{t}, kd2cp*) are 44 glyphs at the end
# of the inventory, after the kdvzf block, so no v3.2 glyph ID moves. The dummies sit right after kdvzf, so FILL_B's
# wildcard keeps its 2 ranges (with the dummies last, it had 3 and FILL_B cost about 5% more on `999/999=`).
# COPY's wildcard gains the kd2 operators and slots as a third range (MEASURED: 3). The sanitizer cost is measured
# directly (check 9: 8 walks, as v3.2).
# v3.3-speed (shared grid + speed-copy's KDIV_NULLS): WILD_KNULL is WILD_KCOPY's 3 ranges plus kdnull, a fourth
# (MEASURED: 4). The sanitizer cost is measured directly (check 9).
KDIV_SHARED_WILDCARD_MAX_RANGES = {
    "WILD_KCOPY": MAX_DOCUMENTED_RANGES + 1,
    constants.KDIV_CLASS_WILD_NULL: MAX_DOCUMENTED_RANGES + 2,
}
KDIV_SHARED_GLYPH_PATTERN = re.compile(r"^kd2(Op_|slot|cp|x)")
COVERAGE_ATTRIBUTES = ("Coverage", "BacktrackCoverage", "InputCoverage", "LookAheadCoverage")
FEA_CLASS_PATTERN = re.compile(r"^@(\w+) = \[(.*)\];\s*$")
CLASS_REFERENCE_PREFIX = "@"
# Independent name-pattern derivation of the GDEF classes (see glyph_inventory naming functions).
LIGATURE_NAME_PATTERN = re.compile(r"^(dH\d|ptH|padH|bq|bx[LMTU]\d|mBd\d)$")
# Tiered builds only: the short tier's per-operand hidden operands (glyph_inventory tier_hidden_*).
TIER_LIGATURE_NAME_PATTERN = re.compile(r"^(hd\d[PN]_\d|hpt\d|hpad\d)$")
MARK_NAME_PATTERN = re.compile(r"^(combiningmark|xb(Mb|Mt|T)\d|xsR_\d_\d|mZ)$")
# Multi-digit division builds only (independent of div_grid's GDEF functions): B digits and padding, the
# cells, heads and dividends of rows 1..4 are ligatures; the null slot, the final-row cells and the
# comparison states are marks; head 4 (the quotient holder) and the final-row blanks stay bases.
KDIV_LIGATURE_NAME_PATTERN = re.compile(
    r"^(kdpad|kdF\d_\d+|kdFz\d+|kdV(\d|z)|kddvd\d|kdhb[1-3]|kdhd[1-3]_\d+_[01]|kdvbt?[1-5]|kdvf[1-5]_\d"
    r"|kdvo\d_(A|I|S|Sm)\d)$")
# v3.1 trims: row 1's c_0 carries the dividend digit (kdvz{d}, after FILL_B kdvzf{d}_{b}); ligatures like the cells.
KDIV_TRIM_LIGATURE_NAME_PATTERN = re.compile(r"^(kdvz\d|kdvzf\d_\d)$")
# speed-dummy (shared grid): a 2-digit divisor's dummy top cells are ligatures like the cells they stand in for;
# its operator, slots and copied digits stay bases like the K = 3 ones.
KDIV_SHARED_LIGATURE_NAME_PATTERN = re.compile(r"^(kd2x|kd2xF)$")
KDIV_MARK_NAME_PATTERN = re.compile(r"^(kdnull|kdvF\d_[AI]\d|kdc\d_[01]|kdS(\d|n|z)|kdD(ev\d|evZ|pre|post))$")
GDEF_CLASS_BASE = 1
GDEF_CLASS_LIGATURE = 2
GDEF_CLASS_MARK = 3
HELPER_LAYER_GLYPHS = (constants.NOTDEF, constants.GLYPH_GHOST, inventory.GLYPH_UNDERBAR)
# D50 allow-list: the ONLY internal glyphs with an advance. A sealed result glyph that REVEAL has not
# uncovered draws a pending block at digit width, because from HarfBuzz 15.2 an abort can stop REVEAL
# part-way and the unrevealed part must show as blocks, not vanish and leave a truncated number. REVEAL
# uncovers or re-hides every one of them, so no finished shaping contains one (tests/test_abort_engines.py).
PENDING_GLYPHS = tuple(inventory.HIDDEN_TO_SEALED.values())
PENDING_COMPONENTS = [constants.GLYPH_PENDING_BLOCK, inventory.GLYPH_UNDERBAR]
SANITY_TEXT = " 129+871="
SANITY_RESULT_GLYPHS = ["res1", "res0", "res0", "res0"]
SANITY_RESULT_PREFIX = inventory.VISIBLE_PREFIX
NO_RESULTS_ANYWHERE = "-"
KEY_TIERS_DIR = "dir"
KEY_TIER1_DIGITS = "tier1_digits"
KEY_QMARK_STYLE = "qmark_style"
KEY_DIV_DIGITS = "div_digits"
# Set once by main() (configure_tiers): the --tiers-dir directory (None: the shipped fonts), the W1 read
# from the build's stats (None: a single-frame build) and the `=?` drawing read from its display map (None:
# a `--qmark off` build).
TIERS_BUILD = {KEY_TIERS_DIR: None, KEY_TIER1_DIGITS: None, KEY_QMARK_STYLE: None, KEY_DIV_DIGITS: None}
REPORT_PATH_TIERS = os.path.join(constants.REPORTS_DIR, "invariants-tiers.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--skip-sanitizer", action="store_true",
                            help="skip check 9 (the aliased-walk search is the slowest part, a few seconds per font)")
        parser.add_argument("--tiers-dir", default=None,
                            help="check the tiered-rod prototype builds in this directory instead (see the docstring)")
        parser.add_argument("--report", default=None, help="report path (default tests/reports/invariants.json, "
                                                           "or invariants-tiers.json with --tiers-dir)")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def record(results, label, check_name, passed, detail):
    """Append one check result and print it as a PASS/FAIL line.

    Args:
        results: list of result dicts being collected.
        label: font label, e.g. Regular/ttf.
        check_name: short name of the check.
        passed: True for PASS.
        detail: text with the numbers behind the verdict.
    """
    try:
        status = STATUS_PASS if passed else STATUS_FAIL
        results.append({"font": label, "check": check_name, "status": status, "detail": detail})
        print(f"{status} [{label}] {check_name}: {detail}")
    except Exception as error:
        raise RuntimeError(f"record({label}, {check_name}) failed: {error}") from error


def artefact_paths(style):
    """Return the artefact paths (ttf, woff2, fea, display_map, stats) of one style under test.

    The default fonts' paths, or the tiered-rod prototype's in --tiers-dir.

    Args:
        style: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        build_dir = TIERS_BUILD[KEY_TIERS_DIR]
        if build_dir is None:
            return constants.font_paths(style)
        return testlib.tiers_font_paths(build_dir, style)
    except Exception as error:
        raise RuntimeError(f"artefact_paths({style}) failed: {error}") from error


def expected_top_level_lookups():
    """Return the top-level lookup names in LookupList order for the build under test (REVEAL_EQ after REVEAL
    for a `=?` build, the grid passes for a division build)."""
    try:
        return constants.top_level_lookups(TIERS_BUILD[KEY_TIER1_DIGITS], TIERS_BUILD[KEY_QMARK_STYLE],
                                           TIERS_BUILD[KEY_DIV_DIGITS])
    except Exception as error:
        raise RuntimeError(f"expected_top_level_lookups failed: {error}") from error


def expected_forward_lookups():
    """Return the forward (Type 1/2/6) top-level lookup names in order for the build under test."""
    try:
        return constants.forward_lookups(TIERS_BUILD[KEY_TIER1_DIGITS])
    except Exception as error:
        raise RuntimeError(f"expected_forward_lookups failed: {error}") from error


def glyph_specs(stats, style):
    """Return the glyph inventory of the build under test (with the tier glyphs when the build has tiers, the
    `=?` glyphs of its drawing when it has the mark, and the grid glyphs of a division build).

    Args:
        stats: build statistics (max_digits, and tier1_digits for a tiered build).
        style: font style (its display map names the `=?` drawing, build_qmark_style).
    """
    try:
        return inventory.build_inventory(stats["max_digits"],
                                         tier1_digits=stats.get(constants.DISPLAY_KEY_TIER1_DIGITS),
                                         qmark=build_qmark_style(style), div_digits=build_div_digits(style))
    except Exception as error:
        raise RuntimeError(f"glyph_specs failed: {error}") from error


def configure_tiers(build_dir):
    """Point the checks at the fonts under test and read their W1, `=?` drawing and K; return the styles present.

    Args:
        build_dir: None for the shipped fonts, else the --output-dir of a `--variant-name Tiers` build.
    """
    try:
        TIERS_BUILD[KEY_TIERS_DIR] = None if build_dir is None else os.path.abspath(build_dir)
        styles = [style for style in STYLES if os.path.exists(artefact_paths(style)["ttf"])]
        if not styles:
            raise RuntimeError(f"no {constants.FAMILY_NAME}{constants.TIERS_FAMILY_SUFFIX}-<style>.ttf in {build_dir}")
        with open(artefact_paths(styles[0])["stats"], encoding="utf-8") as stats_file:
            TIERS_BUILD[KEY_TIER1_DIGITS] = json.load(stats_file).get(constants.DISPLAY_KEY_TIER1_DIGITS)
        TIERS_BUILD[KEY_QMARK_STYLE] = build_qmark_style(styles[0])
        TIERS_BUILD[KEY_DIV_DIGITS] = build_div_digits(styles[0])
        # v4 (D67): the x engine (register, ripple or csa) and N of the fonts under test name their lookups.
        widths, _display = testlib.load_display_map(artefact_paths(styles[0])["display_map"])
        constants.MUL_GRID_STATE["mode"] = widths.mul_grid
        constants.MUL_GRID_STATE["digits"] = int(widths)
        # v4 (D68): the expected lookup list and inventory follow the build's division path.
        constants.KDIV_PATH_STATE["path"] = build_div_path(styles[0])
        return styles
    except Exception as error:
        raise RuntimeError(f"configure_tiers({build_dir}) failed: {error}") from error


def build_qmark_style(style):
    """Return the `=?` drawing of the built font of one style (v3 item 2.8, D57: its display map's
    qmark_style; a map of the first prototype with only the qmark flag means wide), or None for a build
    without the mark (`--qmark off`).

    Args:
        style: font style.
    """
    try:
        with open(artefact_paths(style)["display_map"], encoding="utf-8") as display_file:
            payload = json.load(display_file)
        if not payload.get(constants.DISPLAY_KEY_QMARK):
            return None
        return payload.get(constants.DISPLAY_KEY_QMARK_STYLE, constants.QMARK_STYLE_WIDE)
    except Exception as error:
        raise RuntimeError(f"build_qmark_style({style}) failed: {error}") from error


def font_is_qmark(font):
    """Return True if a font is a `=?` build (it holds the eqShown glyph that REVEAL_EQ writes).

    Args:
        font: TTFont.
    """
    try:
        return constants.GLYPH_EQ_SHOWN in {constants.internal_glyph_name(name) for name in font.getGlyphOrder()}
    except Exception as error:
        raise RuntimeError(f"font_is_qmark failed: {error}") from error


def check_qmark_build(results, label, style, font):
    """Check 0q: the font, its display map and the build under test agree on `=?` (v3 item 2.8, D57).

    Args:
        results: list collecting results.
        label: font label.
        style: font style.
        font: TTFont.
    """
    try:
        qmark_style = build_qmark_style(style)
        record(results, label, "0q `=?`: the font (eqShown), its display map and the build under test agree",
               (qmark_style is not None) == font_is_qmark(font) and qmark_style == TIERS_BUILD[KEY_QMARK_STYLE],
               f"display map style={qmark_style}, build style={TIERS_BUILD[KEY_QMARK_STYLE]}")
    except Exception as error:
        raise RuntimeError(f"check_qmark_build({label}) failed: {error}") from error


def build_div_digits(style):
    """Return K of a multi-digit division build of one style (its display map), or None for main's build.

    Args:
        style: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        with open(artefact_paths(style)["display_map"], encoding="utf-8") as display_file:
            return json.load(display_file).get(constants.DISPLAY_KEY_DIV_DIGITS)
    except Exception as error:
        raise RuntimeError(f"build_div_digits({style}) failed: {error}") from error


def font_div_digits(font):
    """Return K of a font from its glyphs (the largest B position of a kdT tag glyph; for a v4 serial font the
    longest typed divisor, from its kdEqT{b} glyphs), or None (no multi-digit division).

    Args:
        font: TTFont.
    """
    try:
        names = [constants.internal_glyph_name(name) for name in font.getGlyphOrder()]
        if any(SERIAL_TOKEN_PATTERN.match(name) for name in names):
            # v4 serial (D68): the longest typed divisor, from the '=' tags kdEqT{b}.
            return max(int(match.group(1)) for match in (SERIAL_EQ_TAG_PATTERN.match(name) for name in names) if match)
        positions = [int(match.group(1)) for match in (KDIV_B_TAG_PATTERN.match(name) for name in names) if match]
        return max(positions) if positions else None
    except Exception as error:
        raise RuntimeError(f"font_div_digits failed: {error}") from error


def font_div_path(font):
    """Return the division path of a font from its glyphs: DIV_PATH_SERIAL (the completion tokens kstk exist),
    DIV_PATH_GRID (grid B tags kdT{v}_{p}), or None (no multi-digit division).

    Args:
        font: TTFont.
    """
    try:
        names = [constants.internal_glyph_name(name) for name in font.getGlyphOrder()]
        if any(SERIAL_TOKEN_PATTERN.match(name) for name in names):
            return constants.DIV_PATH_SERIAL
        if any(KDIV_B_TAG_PATTERN.match(name) for name in names):
            return constants.DIV_PATH_GRID
        return None
    except Exception as error:
        raise RuntimeError(f"font_div_path failed: {error}") from error


def font_division_module(font):
    """Return the generator module of a font's multi-digit division (div_serial or div_grid).

    Args:
        font: TTFont.
    """
    try:
        return div_serial if font_div_path(font) == constants.DIV_PATH_SERIAL else div_grid
    except Exception as error:
        raise RuntimeError(f"font_division_module failed: {error}") from error


def build_div_path(style):
    """Return the division path of the build of one style (its display map's div_path; a map without it is a
    grid build).

    Args:
        style: font style.
    """
    try:
        with open(artefact_paths(style)["display_map"], encoding="utf-8") as display_file:
            return json.load(display_file).get(constants.DISPLAY_KEY_DIV_PATH, constants.DIV_PATH_GRID)
    except Exception as error:
        raise RuntimeError(f"build_div_path({style}) failed: {error}") from error


def font_div_shared(font):
    """Return True if a grid font runs a 2-digit divisor on the shared grid (speed-dummy: the kd2* glyphs exist).

    Args:
        font: TTFont.
    """
    try:
        return any(KDIV_SHARED_GLYPH_PATTERN.match(constants.internal_glyph_name(name))
                   for name in font.getGlyphOrder())
    except Exception as error:
        raise RuntimeError(f"font_div_shared failed: {error}") from error


def font_div_trim(font):
    """Return True if a grid font carries the v3-compact trims (row 1's c_0 glyphs kdvz{d} exist), else False.

    Args:
        font: TTFont.
    """
    try:
        return any(KDIV_TRIM_LIGATURE_NAME_PATTERN.match(constants.internal_glyph_name(name))
                   for name in font.getGlyphOrder())
    except Exception as error:
        raise RuntimeError(f"font_div_trim failed: {error}") from error


def pending_glyphs(div_digits):
    """Return the D50 allow-list: the sealed glyphs that draw the pending block at digit width (main's, plus
    the barred 0 and 9 of a division build).

    Args:
        div_digits: K or None.
    """
    try:
        if not div_digits:
            return PENDING_GLYPHS
        sealed_entries = (div_serial if constants.serial_path() else div_grid).result_family_entries()[
            inventory.SEALED_PREFIX]
        return PENDING_GLYPHS + tuple(name for name, kind, argument in sealed_entries
                                      if kind == inventory.GRID_ENTRY_COMPOSITE
                                      and argument[0] == constants.DISPLAY_PENDING)
    except Exception as error:
        raise RuntimeError(f"pending_glyphs({div_digits}) failed: {error}") from error


def check_div_build(results, label, style, font):
    """Check 0d (division builds only): the font and its display map agree on K; the cut marker's sealed form
    draws its three squares and the underbar at digit width, the empty sealed glyph draws nothing.

    Args:
        results: list collecting results.
        label: font label.
        style: font style.
        font: TTFont.
    """
    try:
        map_digits, glyph_digits = build_div_digits(style), font_div_digits(font)
        if map_digits is None and glyph_digits is None:
            return
        if font_div_path(font) == constants.DIV_PATH_SERIAL or build_div_path(style) == constants.DIV_PATH_SERIAL:
            record(results, label, "0d serial division build (D68): font (tokens, kdEqT{b} up to b = 20) and display "
                   "map agree on the serial path",
                   font_div_path(font) == build_div_path(style) == constants.DIV_PATH_SERIAL and map_digits is not None
                   and glyph_digits == constants.SERIAL_MAX_DIVISOR_DIGITS,
                   f"display map path={build_div_path(style)} K={map_digits}, font path={font_div_path(font)} "
                   f"longest divisor={glyph_digits}")
        else:
            record(results, label, "0d division build: font (kdT glyphs) and display map agree on K",
                   map_digits == glyph_digits, f"display map K={map_digits}, glyphs K={glyph_digits}")
        glyf_table = font["glyf"]
        metrics = font[TABLE_HMTX].metrics
        cut_components = [component.glyphName for component in
                          getattr(glyf_table[constants.KDIV_SEALED_CUT], "components", [])]
        record(results, label, "0d the cut marker's sealed form draws pendingCut + underbar at digit width (not a "
               "block, not a point)",
               cut_components == [constants.GLYPH_PENDING_CUT, inventory.GLYPH_UNDERBAR]
               and metrics[constants.KDIV_SEALED_CUT][0] == constants.ADVANCE_WIDTH,
               f"components={cut_components}, advance={metrics[constants.KDIV_SEALED_CUT][0]}")
        null_glyph = glyf_table[constants.KDIV_SEALED_NULL]
        record(results, label, "0d the empty sealed glyph draws nothing at zero width (a block would read as a digit)",
               getattr(null_glyph, "numberOfContours", 0) == 0 and metrics[constants.KDIV_SEALED_NULL][0] == 0,
               f"contours={getattr(null_glyph, 'numberOfContours', 0)}, advance={metrics[constants.KDIV_SEALED_NULL][0]}")
    except Exception as error:
        raise RuntimeError(f"check_div_build({label}) failed: {error}") from error


def check_div_views(results, label, font, names):
    """Check 2 (division builds only): each grid view's mark filtering set holds exactly its documented marks.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
        names: {top-level lookup name: lookup index}.
    """
    try:
        if font_div_digits(font) is None:
            return
        lookups = font[TABLE_GSUB].table.LookupList.Lookup
        mark_sets = [set(coverage.glyphs) for coverage in font[TABLE_GDEF].table.MarkGlyphSetsDef.Coverage]
        if font_div_path(font) == constants.DIV_PATH_SERIAL:
            check_serial_views(results, label, font, names, lookups, mark_sets)
            return
        grid_marks = set(div_grid.gdef_marks())
        wrong = {}
        for name, index in names.items():
            if lookups[index].LookupFlag & FLAG_USE_MARK_FILTERING_SET == 0:
                continue
            shown = mark_sets[lookups[index].MarkFilteringSet]
            expected = {constants.KDIV_GLYPH_NULL} if name in KDIV_VIEW_NULL_ONLY else grid_marks
            if shown != expected:
                wrong[name] = (len(shown), len(expected))
        record(results, label, "2 grid views: QREAD and FREAD see only the null slot among the marks; RREAD and the "
               "comparison passes see exactly the grid's marks (null slot, final-row cells, comparison states)",
               not wrong, f"mismatches (shown, expected)={wrong}" if wrong else f"{len(mark_sets)} mark filtering sets")
    except Exception as error:
        raise RuntimeError(f"check_div_views({label}) failed: {error}") from error


def check_serial_views(results, label, font, names, lookups, mark_sets):
    """Check 2 (v4 serial builds, D68): KS_SNAP{j} sees exactly phase j's snapshot holders; the comparison passes
    (KS_EQ*, KS_DECIDE, KS_STATUS) see exactly the comparison cells (independent name patterns).

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
        names: {top-level lookup name: lookup index}.
        lookups: the GSUB LookupList lookups.
        mark_sets: the GDEF mark glyph sets.
    """
    try:
        glyph_names = font.getGlyphOrder()
        compare = {name for name in glyph_names if SERIAL_COMPARE_PATTERN.match(constants.internal_glyph_name(name))}
        wrong = {}
        for name, index in names.items():
            if lookups[index].LookupFlag & FLAG_USE_MARK_FILTERING_SET == 0:
                continue
            shown = mark_sets[lookups[index].MarkFilteringSet]
            if name.startswith(constants.LOOKUP_SERIAL_SNAP):
                phase = name[len(constants.LOOKUP_SERIAL_SNAP):]
                expected = {glyph for glyph in glyph_names
                            if (SERIAL_HOLDER_PATTERN.match(constants.internal_glyph_name(glyph)) or [None, None])[1]
                            == phase}
            else:
                expected = compare
            if shown != expected or not expected:
                wrong[name] = (len(shown), len(expected))
        record(results, label, "2 serial views: KS_SNAP{j} sees only phase j's holders; KS_EQ*, KS_DECIDE and "
               "KS_STATUS see exactly the comparison cells (remainder cells, summaries, decisions)",
               not wrong, f"mismatches (shown, expected)={wrong}" if wrong else f"{len(mark_sets)} mark filtering sets")
    except Exception as error:
        raise RuntimeError(f"check_serial_views({label}) failed: {error}") from error


def first_glyph_coverage(subtable):
    """Return the glyph names a GSUB subtable can start at (its first-glyph coverage, what HarfBuzz's lookup
    digest is built from).

    Args:
        subtable: a fontTools GSUB subtable (not an Extension wrapper).
    """
    try:
        mapping = getattr(subtable, "mapping", None)
        if mapping is not None:
            return set(mapping)
        input_coverage = getattr(subtable, "InputCoverage", None)
        if input_coverage:
            return set(input_coverage[0].glyphs)
        coverage = getattr(subtable, "Coverage", None)
        if coverage is not None:
            return set(coverage.glyphs)
        ligatures = getattr(subtable, "ligatures", None)
        return set(ligatures or ())
    except Exception as error:
        raise RuntimeError(f"first_glyph_coverage failed: {error}") from error


def check_serial_digest(results, label, font, names):
    """Check 2 (v4 serial builds, D68, on the shared layout glyph_blocks.py): HarfBuzz skips a lookup whose coverage
    digest misses the buffer's, and one part of the digest keys on the shift-6 residue (64-ID block mod 64). The
    build's residues are partitioned by category (glyph_blocks.check_partition on the font's own glyph IDs and its
    <font>.layout.json), and every serial pass starts only at glyphs of category D: so a line without a 2..20-digit
    division (no D glyph in its buffer) skips every serial pass.

    Args:
        results: list collecting results.
        label: font label ("<style>/<source>").
        font: TTFont.
        names: {top-level lookup name: lookup index}.
    """
    try:
        if font_div_path(font) != constants.DIV_PATH_SERIAL:
            return
        import glyph_blocks  # v4 only
        style = label.split("/", 1)[0]
        layout_file = constants.layout_path(artefact_paths(style)["stats"])
        categories = {}
        if os.path.exists(layout_file):
            with open(layout_file, encoding="utf-8") as handle:
                layout = json.load(handle)
            for category, glyph_names in layout[constants.LAYOUT_KEY_CATEGORIES].items():
                categories.update({name: category for name in glyph_names})
        lookups = font[TABLE_GSUB].table.LookupList.Lookup
        order = [constants.internal_glyph_name(glyph) for glyph in font.getGlyphOrder()]
        serial_names = set(constants.serial_lookups())
        starts = {name: set() for name in serial_names}
        for name, index in names.items():
            if name in serial_names:
                for subtable in inner_subtables(lookups[index]):
                    starts[name] |= {constants.internal_glyph_name(glyph) for glyph in first_glyph_coverage(subtable)}
        try:
            partitioned = glyph_blocks.check_partition(order, categories)
            shared = ""
        except RuntimeError as partition_error:
            partitioned = False
            shared = str(partition_error)
        division = constants.LAYOUT_CATEGORY_DIV
        outside = sorted(name for name, glyphs in starts.items()
                         if any(glyph_blocks.top_category(glyph_blocks.category_of(categories, glyph)) != division
                                for glyph in glyphs))
        record(results, label, "2 serial digest: the residues are partitioned by layout category and every serial pass "
               "starts only at D glyphs (HarfBuzz skips every serial pass on a line without a long division)",
               bool(categories) and partitioned and not outside and len(starts) == len(serial_names),
               f"{len(serial_names)} serial passes, {len(set().union(*starts.values()))} start glyphs, "
               f"{len(categories)} tagged glyphs, partition={partitioned} {shared[:120]}, passes starting outside D="
               f"{outside[:5]}")
    except Exception as error:
        raise RuntimeError(f"check_serial_digest({label}) failed: {error}") from error


def load_stats(style):
    """Return the build statistics dictionary of one font style.

    Args:
        style: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        with open(artefact_paths(style)["stats"], encoding="utf-8") as stats_file:
            return json.load(stats_file)
    except Exception as error:
        raise RuntimeError(f"load_stats({style}) failed: {error}") from error


def load_font(style, source):
    """Return the TTFont of one font style read from its TTF or its WOFF2 file.

    Args:
        style: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
        source: SOURCE_TTF or SOURCE_WOFF2.
    """
    try:
        return testlib.open_font(artefact_paths(style)[source])
    except Exception as error:
        raise RuntimeError(f"load_font({style}, {source}) failed: {error}") from error


def feature_lookup_lists(font):
    """Return {feature tag: ordered list of lookup indexes} and the number of feature records.

    Args:
        font: TTFont with a GSUB table.
    """
    try:
        by_tag = {}
        records = font[TABLE_GSUB].table.FeatureList.FeatureRecord
        for feature_record in records:
            by_tag.setdefault(feature_record.FeatureTag, []).extend(feature_record.Feature.LookupListIndex)
        return by_tag, len(records)
    except Exception as error:
        raise RuntimeError(f"feature_lookup_lists failed: {error}") from error


def top_level_names(font):
    """Return {lookup name: lookup index}: the lookups referenced by features, in index order,
    named by constants.TOP_LEVEL_LOOKUPS (plus REVEAL_EQ for a v3 qmark build; None when the counts differ).

    Args:
        font: TTFont with a GSUB table.
    """
    try:
        by_tag, _count = feature_lookup_lists(font)
        indexes = sorted({index for lookup_list in by_tag.values() for index in lookup_list})
        expected = expected_top_level_lookups()
        if len(indexes) != len(expected):
            return None
        return dict(zip(expected, indexes))
    except Exception as error:
        raise RuntimeError(f"top_level_names failed: {error}") from error


def inner_type(lookup):
    """Return the real lookup type of a lookup, looking through a Type 7 Extension wrapper.

    Args:
        lookup: a fontTools Lookup.
    """
    try:
        if lookup.LookupType == TYPE_EXTENSION:
            return lookup.SubTable[0].ExtensionLookupType
        return lookup.LookupType
    except Exception as error:
        raise RuntimeError(f"inner_type failed: {error}") from error


def inner_subtables(lookup):
    """Return the real subtables of a lookup, looking through Extension wrappers.

    Args:
        lookup: a fontTools Lookup.
    """
    try:
        if lookup.LookupType == TYPE_EXTENSION:
            return [subtable.ExtSubTable for subtable in lookup.SubTable]
        return list(lookup.SubTable)
    except Exception as error:
        raise RuntimeError(f"inner_subtables failed: {error}") from error


def check_features(results, label, font):
    """Check 1: features are exactly rlig (computing lookups) and the allow-listed display features.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
    """
    try:
        by_tag, record_count = feature_lookup_lists(font)
        names = top_level_names(font)
        expected_tags = sorted(list(constants.FEATURE_TAGS) + list(constants.DISPLAY_FEATURE_TAGS))
        record(results, label, f"1 feature tags are exactly rlig + {', '.join(constants.DISPLAY_FEATURE_TAGS)}",
               sorted(by_tag) == expected_tags and record_count == len(expected_tags),
               f"tags={sorted(by_tag)} records={record_count}")
        if names is None:
            record(results, label, "1 top-level lookup count", False,
                   f"lookups referenced by features != {len(expected_top_level_lookups())}")
            return
        div_digits = font_div_digits(font)
        display_lookups = constants.display_lookups(div_digits)
        computing = {names[name] for name in expected_top_level_lookups() if name not in display_lookups}
        display = {names[name] for name in display_lookups}
        rlig_set = set(by_tag.get(constants.FEATURE_TAGS[0], []))
        record(results, label, "1 rlig holds every computing lookup and no display lookup",
               rlig_set == computing and not rlig_set & display,
               f"rlig={len(rlig_set)} expected computing={len(computing)} overlap with display={len(rlig_set & display)}")
        for feature_tag, lookup_names in constants.display_features(div_digits):
            feature_set = set(by_tag.get(feature_tag, []))
            expected_set = {names[name] for name in lookup_names}
            record(results, label, f"1 {feature_tag} holds exactly its display lookups ({', '.join(lookup_names)})",
                   feature_set == expected_set and not feature_set & rlig_set,
                   f"{feature_tag}={sorted(feature_set)} expected={sorted(expected_set)}")
        check_caps_lookups(results, label, font, names)
        check_remainder_form_lookups(results, label, font, names)
    except Exception as error:
        raise RuntimeError(f"check_features({label}) failed: {error}") from error


def expected_remainder_form_joins():
    """Return {component tuple: output glyph} that REMFORM_JOIN must hold (D55), built from the test
    oracle's decimal quotients (testlib.decimal_quotient, number theory) and the visible glyph names."""
    try:
        expected = {}
        for divisor in range(2, constants.RADIX):
            for remainder in range(1, divisor):
                fraction = testlib.decimal_quotient(remainder, divisor).split(constants.CHAR_PERIOD, 1)[1]
                components = [inventory.division_point_glyph(inventory.HIDDEN_PREFIX, remainder)]
                for unit in testlib.result_units(fraction):
                    digit = int(unit[0])
                    components.append(inventory.barred_glyph(inventory.HIDDEN_PREFIX, digit)
                                      if unit.endswith(constants.CHAR_COMBINING_OVERLINE)
                                      else f"{inventory.HIDDEN_PREFIX}{digit}")
                expected[tuple(components)] = inventory.remainder_form_glyph(remainder)
        return expected
    except Exception as error:
        raise RuntimeError(f"expected_remainder_form_joins failed: {error}") from error


def check_remainder_form_lookups(results, label, font, names):
    """Check 1 (D55): the ss02 lookups touch hidden result glyphs only, sit between ZEROS and SEAL, and map
    exactly as specified.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
        names: {top-level lookup name: lookup index}.
    """
    try:
        lookups = font[TABLE_GSUB].table.LookupList.Lookup
        joins = {}
        for subtable in inner_subtables(lookups[names[constants.LOOKUP_REMAINDER_FORM_JOIN]]):
            for first_glyph, ligatures in subtable.ligatures.items():
                for ligature in ligatures:
                    joins[(first_glyph,) + tuple(ligature.Component)] = ligature.LigGlyph
        splits = {}
        for subtable in inner_subtables(lookups[names[constants.LOOKUP_REMAINDER_FORM_SPLIT]]):
            splits.update({glyph: tuple(outputs) for glyph, outputs in subtable.mapping.items()})
        ligatures = {inventory.remainder_form_glyph(remainder) for remainder in range(1, constants.RADIX - 1)}
        expected_splits = {inventory.remainder_form_glyph(remainder): (
            inventory.HIDDEN_REMAINDER, f"{inventory.HIDDEN_PREFIX}{remainder}") for remainder in range(1, constants.RADIX - 1)}
        hidden_glyphs = set(inventory.HIDDEN_TO_VISIBLE) | ligatures
        touched = {glyph for components, output in joins.items() for glyph in components + (output,)}
        touched |= {glyph for source, outputs in splits.items() for glyph in (source,) + outputs}
        record(results, label, "1 REMFORM_JOIN joins exactly every division point + fraction (oracle digits) into its "
               "remainder glyph", joins == expected_remainder_form_joins(),
               f"{len(joins)} ligatures, expected {len(expected_remainder_form_joins())}")
        record(results, label, "1 REMFORM_SPLIT maps each remainder glyph to r + the remainder digit",
               splits == expected_splits, f"{len(splits)} mappings, expected {len(expected_splits)}")
        record(results, label, "1 the ss02 lookups read and write hidden result glyphs (and their ligatures) only",
               touched <= hidden_glyphs, f"other glyphs: {sorted(touched - hidden_glyphs)[:5]}")
        order = [names[name] for name in (constants.LOOKUP_ZEROS, constants.LOOKUP_REMAINDER_FORM_JOIN,
                                           constants.LOOKUP_REMAINDER_FORM_SPLIT, constants.LOOKUP_SEAL)]
        record(results, label, "1 the ss02 lookups run after ZEROS and before SEAL, JOIN then SPLIT",
               order == sorted(order) and len(set(order)) == len(order), f"indexes ZEROS, JOIN, SPLIT, SEAL = {order}")
    except Exception as error:
        raise RuntimeError(f"check_remainder_form_lookups({label}) failed: {error}") from error


def check_caps_lookups(results, label, font, names):
    """Check 1 (C-2): CAPS_LOWER maps exactly a-z to the A-Z glyphs, CAPS_UPPER maps A-Z to themselves.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
        names: {top-level lookup name: lookup index}.
    """
    try:
        lookups = font[TABLE_GSUB].table.LookupList.Lookup
        cmap = font.getBestCmap()
        lowercase = [cmap[code] for code in constants.LATIN_LOWERCASE_RANGE]
        capitals = [cmap[code - constants.LATIN_CASE_OFFSET] for code in constants.LATIN_LOWERCASE_RANGE]
        expected = {constants.LOOKUP_CAPS_LOWER: dict(zip(lowercase, capitals)),
                    constants.LOOKUP_CAPS_UPPER: dict(zip(capitals, capitals))}
        for lookup_name in CAPS_LOOKUPS:
            mapping = {}
            for subtable in inner_subtables(lookups[names[lookup_name]]):
                mapping.update(subtable.mapping)
            record(results, label, f"1 {lookup_name} maps letters to letters only (display only)",
                   mapping == expected[lookup_name],
                   f"{len(mapping)} mappings, expected {len(expected[lookup_name])}")
    except Exception as error:
        raise RuntimeError(f"check_caps_lookups({label}) failed: {error}") from error


def check_lookup_order(results, label, font):
    """Check 2: GLUE first, SEAL the last forward pass, CLOSURE present, index order = TOP_LEVEL_LOOKUPS.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
    """
    try:
        names = top_level_names(font)
        by_tag, _count = feature_lookup_lists(font)
        lookups = font[TABLE_GSUB].table.LookupList.Lookup
        record(results, label, "2 top-level lookup count equals constants.TOP_LEVEL_LOOKUPS", names is not None,
               f"{len(expected_top_level_lookups())} expected")
        if names is None:
            return
        display_lookups = constants.display_lookups(font_div_digits(font))
        rlig_list = by_tag[constants.FEATURE_TAGS[0]]
        record(results, label, "2 rlig lists its lookups in strictly increasing index order",
               rlig_list == sorted(set(rlig_list)), f"first 5 = {rlig_list[:5]}")
        record(results, label, "2 GLUE is the first lookup of rlig and of the whole GSUB program",
               rlig_list[0] == names[constants.LOOKUP_GLUE] == min(names.values()),
               f"GLUE index {names[constants.LOOKUP_GLUE]}, rlig[0]={rlig_list[0]}")
        forward_indexes = [names[name] for name in expected_forward_lookups()]
        record(results, label, "2 FORWARD_LOOKUPS are in strictly increasing index order",
               forward_indexes == sorted(set(forward_indexes)), f"indexes {forward_indexes}")
        seal_index = names[constants.LOOKUP_SEAL]
        later_forward = [name for name, index in names.items()
                         if index > seal_index and inner_type(lookups[index]) in FORWARD_TYPES
                         and name not in display_lookups]
        after_seal = [name for name, index in names.items() if index > seal_index and name not in display_lookups]
        # A v3 qmark build adds REVEAL_EQ (Type 8) right after REVEAL.
        expected_after_seal = ([constants.LOOKUP_REVEAL, constants.LOOKUP_REVEAL_EQ, constants.LOOKUP_CLOSURE]
                               if font_is_qmark(font) else [constants.LOOKUP_REVEAL, constants.LOOKUP_CLOSURE])
        record(results, label, "2 SEAL is the last forward (Type 1/2/6) pass; only REVEAL and CLOSURE follow",
               not later_forward and expected_forward_lookups()[-1] == constants.LOOKUP_SEAL
               and after_seal == expected_after_seal,
               f"SEAL index {seal_index}, forward passes after it={later_forward}, rlig tail after SEAL={after_seal}")
        wrong_types = {name: (inner_type(lookups[index]), EXPECTED_INNER_TYPES[name])
                       for name, index in names.items() if inner_type(lookups[index]) != EXPECTED_INNER_TYPES[name]}
        record(results, label, "2 every top-level lookup has its documented inner type", not wrong_types,
               f"mismatches (actual, expected)={wrong_types}" if wrong_types else f"{len(names)} lookups match")
        wrong_flags = {name: (lookups[index].LookupFlag, EXPECTED_LOOKUP_FLAGS.get(name, 0))
                       for name, index in names.items()
                       if lookups[index].LookupFlag != EXPECTED_LOOKUP_FLAGS.get(name, 0)}
        record(results, label, "2 lookup flags: only FETCH_t, SEAL (ligatures) and the grid views (ligatures+marks)",
               not wrong_flags, f"mismatches (actual, expected)={wrong_flags}" if wrong_flags else
               f"flags {sorted(name for name in EXPECTED_LOOKUP_FLAGS if name in names)} as documented, others 0")
        check_closure(results, label, font, names)
        check_div_views(results, label, font, names)
        check_serial_digest(results, label, font, names)
    except Exception as error:
        raise RuntimeError(f"check_lookup_order({label}) failed: {error}") from error


def check_closure(results, label, font, names):
    """Check 2 (CLOSURE): the last rlig lookup is Type 3 and maps the anchor to [anchor, every other glyph].

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
        names: {lookup name: index} of the top-level lookups.
    """
    try:
        closure_index = names[constants.LOOKUP_CLOSURE]
        lookup = font[TABLE_GSUB].table.LookupList.Lookup[closure_index]
        subtables = inner_subtables(lookup)
        alternates = subtables[0].alternates if len(subtables) == 1 else {}
        anchor = constants.CLOSURE_ANCHOR_GLYPH
        targets = alternates.get(anchor, [])
        expected = [name for name in font.getGlyphOrder() if name != constants.NOTDEF]
        record(results, label, "2 CLOSURE is the last top-level lookup and maps zero to [zero, every other glyph]",
               closure_index == max(names.values()) and list(alternates) == [anchor] and targets[:1] == [anchor]
               and sorted(targets) == sorted(expected),
               f"CLOSURE index {closure_index} (last={max(names.values())}), anchors={list(alternates)}, "
               f"alternates={len(targets)} of {len(expected)} glyphs (without .notdef)")
    except Exception as error:
        raise RuntimeError(f"check_closure({label}) failed: {error}") from error


def check_tables(results, label, style, font, stats):
    """Check 3: no morx/mort/kerx; COLR/CPAL only in LCD, with the build's layer count.

    Args:
        results: list collecting results.
        label: font label.
        style: font style.
        font: TTFont.
        stats: build statistics of this style.
    """
    try:
        present = [tag for tag in FORBIDDEN_TABLES if tag in font]
        record(results, label, "3 no morx / mort / kerx table", not present,
               f"tables={sorted(font.keys())}" if present else f"none of {FORBIDDEN_TABLES}; {len(font.keys())} tables")
        has_color = [tag for tag in COLOR_TABLES if tag in font]
        if style == constants.STYLE_LCD:
            layer_count = len(font["COLR"].ColorLayers) if "COLR" in font else -1
            expected = sum(1 for spec in glyph_specs(stats, style)
                           if inventory.has_color_layers(spec))
            record(results, label, "3 LCD has COLR + CPAL with the build's layer count",
                   len(has_color) == len(COLOR_TABLES) and layer_count == stats["colr_result_glyphs"] == expected,
                   f"COLR layers={layer_count}, stats colr_result_glyphs={stats['colr_result_glyphs']}, "
                   f"inventory result glyphs with component layers={expected}")
        else:
            record(results, label, "3 no COLR / CPAL (forced-colours mode drops COLR fonts, D27)", not has_color,
                   f"colour tables present={has_color}" if has_color else "none")
        missing_vertical = [tag for tag in VERTICAL_TABLES if tag not in font]
        record(results, label, "3 vhea + vmtx present (upright vertical text, RT4-C C-7)", not missing_vertical,
               f"missing={missing_vertical}" if missing_vertical else "both present")
    except Exception as error:
        raise RuntimeError(f"check_tables({label}) failed: {error}") from error


def check_advances(results, label, style, font, stats):
    """Check 4: every internal glyph has advance 0, and every advance equals the inventory's.

    Args:
        results: list collecting results.
        label: font label.
        style: font style (a qmark or division build is compared with its own inventory).
        font: TTFont.
        stats: build statistics (for N).
    """
    try:
        specs = glyph_specs(stats, style)
        allowed_pending = pending_glyphs(build_div_digits(style))
        glyph_order = font.getGlyphOrder()
        record(results, label, "4 glyph order equals the generator's inventory order",
               glyph_order == [spec.name for spec in specs], f"{len(glyph_order)} glyphs vs {len(specs)} in the inventory")
        typed = set(font.getBestCmap().values())
        metrics = font[TABLE_HMTX].metrics
        internal = [spec.name for spec in specs
                    if spec.display in (constants.DISPLAY_UNFINISHED, constants.DISPLAY_EMPTY, constants.DISPLAY_PENDING)
                    and spec.name not in typed and spec.name not in HELPER_LAYER_GLYPHS]
        nonzero = {name: metrics[name][0] for name in internal
                   if metrics[name][0] != 0 and name not in allowed_pending}
        record(results, label, "4 every internal glyph has advance width 0 (D33 fail-closed), except the D50 "
               "pending glyphs", not nonzero,
               f"{len(internal)} internal glyphs ({len(allowed_pending)} allow-listed pending), {len(nonzero)} other "
               f"with a non-zero advance {dict(list(nonzero.items())[:5])}")
        pending_specs = [spec for spec in specs if spec.display == constants.DISPLAY_PENDING]
        glyf_table = font["glyf"]
        bad_pending = [name for name in allowed_pending
                       if metrics[name][0] != constants.ADVANCE_WIDTH
                       or [component.glyphName for component in getattr(glyf_table[name], "components", [])]
                       != PENDING_COMPONENTS]
        record(results, label, "4 the D50 pending glyphs (and only they) draw the pending block at digit width",
               not bad_pending and sorted(spec.name for spec in pending_specs) == sorted(allowed_pending),
               f"{len(allowed_pending)} sealed glyphs, {len(pending_specs)} pending in the inventory, "
               f"not block + underbar at {constants.ADVANCE_WIDTH}: {bad_pending[:5]}")
        mismatched = [spec.name for spec in specs if metrics[spec.name][0] != spec.advance]
        record(results, label, "4 every glyph's hmtx advance equals the inventory's", not mismatched,
               f"{len(specs) - len(mismatched)}/{len(specs)} match {mismatched[:5]}")
        if TABLE_VMTX in font:
            vertical = font[TABLE_VMTX].metrics
            # The D50 pending glyphs are visible blocks: 1 em vertically too (the rule checked just below).
            vertical_nonzero = [name for name in internal if vertical[name][0] != 0 and name not in allowed_pending]
            record(results, label, "4 every internal glyph has vertical advance 0 (RT4-C C-7), except the D50 "
                   "pending glyphs", not vertical_nonzero,
                   f"{len(internal)} internal glyphs ({len(allowed_pending)} allow-listed pending), "
                   f"{len(vertical_nonzero)} other non-zero {vertical_nonzero[:5]}")
            vertical_wrong = [spec.name for spec in specs
                              if vertical[spec.name][0] != (constants.VERTICAL_ADVANCE if spec.advance > 0 else 0)]
            record(results, label, "4 vertical advance is 1 em exactly for the glyphs with a width", not vertical_wrong,
                   f"{len(specs) - len(vertical_wrong)}/{len(specs)} match {vertical_wrong[:5]}")
    except Exception as error:
        raise RuntimeError(f"check_advances({label}) failed: {error}") from error


def check_agl_text(results, label, raw_names, specs):
    """Check 4c (RT8-N): the post names are unique, and the AGL reading of every name is the glyph's intended PDF text
    (D49 C-1): a cmap glyph's name reads as its own character or is a name Quartz takes from the cmap; every other
    glyph's name reads as the character it stands for (U+0020 for rods, grid cells and result digits).

    The AGL reading is fontTools.agl.toUnicode, independent of the build's naming code.

    Args:
        results: list collecting results.
        label: font label.
        raw_names: the post names by glyph ID as stored in the font.
        specs: GlyphSpec list of the build (the glyph order).
    """
    try:
        from fontTools import agl

        cmap_glyphs = set(constants.CMAP_ENTRIES.values())
        wrong = []
        result_texts = []
        for raw_name, spec in zip(raw_names, specs):
            if spec.name in cmap_glyphs or spec.name == constants.NOTDEF:
                continue
            stands_for = (spec.display if not spec.is_result and len(spec.display) == 1
                          and ord(spec.display) in constants.CMAP_ENTRIES else chr(constants.EXPORT_FILLER_CODE_POINT))
            if agl.toUnicode(raw_name) != stands_for:
                wrong.append((raw_name, spec.name, stands_for))
            if spec.is_result and agl.toUnicode(raw_name) != chr(constants.EXPORT_FILLER_CODE_POINT):
                result_texts.append(raw_name)
        duplicates = len(raw_names) - len(set(raw_names))
        record(results, label, "4c post names are unique (Apple FontValidator, PostScript Type 42 CharStrings; RT8-N)",
               duplicates == 0, f"{len(set(raw_names))} distinct names for {len(raw_names)} glyphs")
        record(results, label, "4c every non-cmap glyph's name AGL-parses to its intended PDF text (D49 C-1); no result "
               "glyph reads as a character", not wrong and not result_texts,
               f"mismatches {wrong[:3]}; result glyphs not U+0020 {result_texts[:3]}")
    except Exception as error:
        raise RuntimeError(f"check_agl_text({label}) failed: {error}") from error


def check_apple_font_validator(results, style):
    """Check 12 (RT8-N F2): Apple FontValidator (Font Book's validation and install check) reports 0 failures and 0
    warnings for the style's TTF. Off macOS the validator does not exist: SKIPPED LOUDLY (printed, not recorded); on
    macOS a missing validator fails.

    Args:
        results: list collecting results.
        style: font style.
    """
    try:
        import subprocess
        import tempfile

        label = f"{style}/ttf"
        if not os.path.exists(constants.APPLE_FONT_VALIDATOR):
            if sys.platform == "darwin":
                record(results, label, "12 Apple FontValidator: 0 failures, 0 warnings", False,
                       f"validator missing at {constants.APPLE_FONT_VALIDATOR}")
            else:
                print(f"!!!!!! SKIPPED [{label}] 12 Apple FontValidator: not macOS !!!!!!")
            return
        with tempfile.TemporaryDirectory() as scratch:
            report_path = os.path.join(scratch, "fontvalidator.json")
            completed = subprocess.run([constants.APPLE_FONT_VALIDATOR, *constants.APPLE_FONT_VALIDATOR_ARGUMENTS,
                                        "-report_output", report_path, artefact_paths(style)[SOURCE_TTF]],
                                       capture_output=True, text=True,
                                       timeout=constants.APPLE_FONT_VALIDATOR_TIMEOUT_SECONDS)
            with open(report_path, encoding="utf-8") as report_file:
                report = json.load(report_file)
        failures, warnings = [], []
        for detail in report.get("Details", []):
            for font_entry in detail.get("validation", {}).get("fonts", []):
                failures += font_entry.get("failures", [])
                warnings += font_entry.get("warnings", [])
        record(results, label, "12 Apple FontValidator: 0 failures, 0 warnings (Font Book's install check; RT8-N F2)",
               completed.returncode == 0 and not failures and not warnings and report.get("Failures", 1) == 0,
               f"exit {completed.returncode}, failures {failures}, warnings {warnings}")
    except Exception as error:
        raise RuntimeError(f"check_apple_font_validator({style}) failed: {error}") from error


def check_export_names(results, label, style, source, stats):
    """Check 4b (C-1): the shipped post-table names tell Quartz-made PDFs the typed text and nothing more.

    Args:
        results: list collecting results.
        label: font label.
        style: font style.
        source: SOURCE_TTF or SOURCE_WOFF2.
        stats: build statistics (for N).
    """
    try:
        specs = glyph_specs(stats, style)
        id_names = constants.load_glyph_id_names(artefact_paths(style)[source])
        if id_names is not None:
            # A build with an ID map (v3-size B): format 3 has no names; "shared" names every non-cmap glyph
            # `uniXXXX` (the character it stands for, U+0020 for the rest) once, without the internal suffix.
            post_format = TTFont(artefact_paths(style)[source])[constants.TABLE_POST].formatType
            map_ok = id_names == [spec.name for spec in specs]
            if post_format == constants.POST_FORMAT_NO_NAMES:
                record(results, label, "4b name-free post: format 3 and the glyph-ID map equals the inventory",
                       map_ok, f"post format {post_format}, {len(id_names)} map entries vs {len(specs)} glyphs")
                return
            expected = {internal: renamed.split(constants.EXPORT_NAME_SEPARATOR)[0]
                        for internal, renamed in build_font.export_name_map(specs).items()}
            shared_names = [expected.get(spec.name, spec.name) for spec in specs]
            with open(artefact_paths(style)["display_map"], encoding="utf-8") as display_file:
                post_form = json.load(display_file).get(constants.DISPLAY_KEY_POST_FORMAT)
            if post_form == constants.POST_FORMAT_ARGUMENT_UNIQUE:
                # v3.1 (RT8-N): uXXXX.<n> for every non-cmap glyph, all distinct.
                expected_names = build_font.short_unique_names(specs)
                raw_names = TTFont(artefact_paths(style)[source]).getGlyphOrder()
                title = ("4b unique short post names: every non-cmap glyph is uXXXX.<n> of its character, all "
                         "distinct, and the glyph-ID map equals the inventory")
                check_agl_text(results, label, raw_names, specs)
            else:
                expected_names = shared_names
                raw_names = [re.sub(r"#\d+$", "", name) for name in TTFont(artefact_paths(style)[source]).getGlyphOrder()]
                title = ("4b shared post names: every non-cmap glyph carries its character's uniXXXX name and the "
                         "glyph-ID map equals the inventory")
            wrong = [(raw, spec.name) for raw, want, spec in zip(raw_names, expected_names, specs) if raw != want]
            distinct = post_form != constants.POST_FORMAT_ARGUMENT_UNIQUE or len(set(raw_names)) == len(raw_names)
            record(results, label, title, map_ok and not wrong and len(raw_names) == len(specs) and distinct,
                   f"{len(specs) - len(wrong)}/{len(specs)} as expected {wrong[:4]}")
            return
        raw_order = TTFont(artefact_paths(style)[source]).getGlyphOrder()
        typed = set(constants.CMAP_ENTRIES.values())
        wrong = []
        result_digit_names = []
        for raw_name, spec in zip(raw_order, specs):
            if spec.name in typed or spec.name == constants.NOTDEF:
                if raw_name != spec.name:
                    wrong.append((raw_name, spec.name))
                continue
            stands_for = (spec.display if not spec.is_result and len(spec.display) == 1
                          and ord(spec.display) in constants.CMAP_ENTRIES else chr(constants.EXPORT_FILLER_CODE_POINT))
            if raw_name != constants.export_glyph_name(ord(stands_for), spec.name):
                wrong.append((raw_name, spec.name))
            match = constants.EXPORT_NAME_PATTERN.match(raw_name)
            if spec.is_result and (match is None or not raw_name.startswith(
                    constants.export_glyph_name(constants.EXPORT_FILLER_CODE_POINT, ""))):
                result_digit_names.append(raw_name)
        record(results, label, "4b post names: typed-character state glyphs name their character, all others U+0020",
               not wrong and len(raw_order) == len(specs), f"{len(specs) - len(wrong)}/{len(specs)} as expected {wrong[:4]}")
        record(results, label, "4b post names: no result glyph names a character (the result never enters a PDF text layer)",
               not result_digit_names, f"result glyphs not on U+0020: {result_digit_names[:4]}")
    except Exception as error:
        raise RuntimeError(f"check_export_names({label}) failed: {error}") from error


def parse_fea_classes(fea_path):
    """Return {class name: list of members (glyph names and @class references)} from a .fea file.

    Args:
        fea_path: path of the generated feature file.
    """
    try:
        definitions = {}
        with open(fea_path, encoding="utf-8") as fea_file:
            for line in fea_file:
                match = FEA_CLASS_PATTERN.match(line)
                if match:
                    definitions[match.group(1)] = match.group(2).split()
        return definitions
    except Exception as error:
        raise RuntimeError(f"parse_fea_classes({fea_path}) failed: {error}") from error


def resolve_class(definitions, class_name):
    """Return the glyph names of a class, resolving nested @class references.

    Args:
        definitions: result of parse_fea_classes.
        class_name: class name without the @.
    """
    try:
        glyphs = []
        for member in definitions[class_name]:
            if member.startswith(CLASS_REFERENCE_PREFIX):
                glyphs.extend(resolve_class(definitions, member[len(CLASS_REFERENCE_PREFIX):]))
            else:
                glyphs.append(member)
        return glyphs
    except Exception as error:
        raise RuntimeError(f"resolve_class({class_name}) failed: {error}") from error


def count_ranges(glyph_ids):
    """Return the number of maximal runs of consecutive glyph IDs in a set of IDs.

    Args:
        glyph_ids: iterable of glyph IDs.
    """
    try:
        ordered = sorted(set(glyph_ids))
        return sum(1 for position, glyph_id in enumerate(ordered) if position == 0 or glyph_id != ordered[position - 1] + 1)
    except Exception as error:
        raise RuntimeError(f"count_ranges failed: {error}") from error


def coverage_glyph_sets(font):
    """Return the set of distinct glyph-name sets that appear as a Coverage table of any subtable
    (chaining-context backtrack / input / lookahead coverages and the Type 8 coverages).

    Args:
        font: TTFont with a GSUB table.
    """
    try:
        found = set()
        for lookup in font[TABLE_GSUB].table.LookupList.Lookup:
            for subtable in inner_subtables(lookup):
                for attribute in COVERAGE_ATTRIBUTES:
                    value = getattr(subtable, attribute, None)
                    if value is None:
                        continue
                    for coverage in (value if isinstance(value, list) else [value]):
                        found.add(frozenset(coverage.glyphs))
        return found
    except Exception as error:
        raise RuntimeError(f"coverage_glyph_sets failed: {error}") from error


def check_wildcard_ranges(results, label, style, font):
    """Check 5: every wildcard class is within its documented number of contiguous glyph-ID ranges.

    The class is resolved from the generated feature file, mapped to the built font's glyph IDs and
    counted in runs of consecutive IDs; the same glyph set must exist as a coverage table of the
    compiled GSUB, whose range count (from the font's own glyph IDs) must be the same.

    Args:
        results: list collecting results.
        label: font label.
        style: font style.
        font: TTFont.
    """
    try:
        definitions = parse_fea_classes(artefact_paths(style)["fea"])
        coverages = coverage_glyph_sets(font)
        glyph_ids = {name: glyph_id for glyph_id, name in enumerate(font.getGlyphOrder())}
        limits = dict(WILDCARD_MAX_RANGES)
        if mul_register.is_register():
            for class_name in GRID_WILDCARDS:
                limits.pop(class_name)
            limits.update(REGISTER_WILDCARD_MAX_RANGES)
        if font_div_path(font) == constants.DIV_PATH_SERIAL:
            limits.update(SERIAL_WILDCARD_MAX_RANGES)
        elif font_div_digits(font) is not None:
            limits.update(KDIV_WILDCARD_MAX_RANGES)
            if font_div_trim(font):
                limits.update(KDIV_TRIM_WILDCARD_MAX_RANGES)
            if font_div_shared(font):
                limits.update(KDIV_SHARED_WILDCARD_MAX_RANGES)
        # speed-copy: KDIV_COPY reads WILD_KNULL (WILD_KCOPY plus kdnull) in a KDIV_NULLS build, else WILD_KCOPY.
        if constants.KDIV_CLASS_WILD_NULL in definitions:
            limits.pop("WILD_KCOPY", None)
        else:
            limits.pop(constants.KDIV_CLASS_WILD_NULL, None)
        for class_name, maximum in limits.items():
            members = set(resolve_class(definitions, class_name))
            unknown = sorted(members - set(glyph_ids))
            ranges = count_ranges(glyph_ids[name] for name in members if name in glyph_ids)
            in_font = frozenset(members) in coverages
            record(results, label, f"5 @{class_name} is at most {maximum} contiguous glyph-ID range(s)",
                   not unknown and in_font and ranges <= maximum,
                   f"{len(members)} glyphs in {ranges} range(s) (limit {maximum}); "
                   f"coverage table in compiled GSUB={'yes' if in_font else 'NO'}"
                   + (f"; glyphs missing from the font {unknown[:3]}" if unknown else ""))
    except Exception as error:
        raise RuntimeError(f"check_wildcard_ranges({label}) failed: {error}") from error


def check_gdef(results, label, font):
    """Check 6: GDEF classes match the generator's sets and an independent name-pattern derivation.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
    """
    try:
        class_defs = font[TABLE_GDEF].table.GlyphClassDef.classDefs
        glyph_order = font.getGlyphOrder()
        actual = {value: {name for name in glyph_order if class_defs.get(name, 0) == value}
                  for value in (0, GDEF_CLASS_BASE, GDEF_CLASS_LIGATURE, GDEF_CLASS_MARK, 4)}
        ligatures = set([inventory.hidden_operand_digit(value) for value in range(constants.RADIX)]
                        + [inventory.GLYPH_HIDDEN_POINT, inventory.GLYPH_HIDDEN_PAD, gsub_program.BLANK]
                        + gsub_program.mul_b_digits())
        tiered = TIERS_BUILD[KEY_TIER1_DIGITS] is not None
        if tiered:
            for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
                ligatures |= set(gsub_program.tier_hidden_glyphs(operand_index)[0])
        if mul_register.is_register():
            # v4 (D67): the used-up B digits are ligatures, mZ is the register's only mark.
            ligatures |= set(mul_register.gdef_ligatures())
            marks = {constants.GLYPH_COMBINING_MARK} | set(mul_register.gdef_marks())
        else:
            marks = {constants.GLYPH_COMBINING_MARK} | set(gsub_program.mul_mark_cells())
        div_digits = font_div_digits(font)
        serial = font_div_path(font) == constants.DIV_PATH_SERIAL
        div_trim = div_digits is not None and not serial and font_div_trim(font)
        if div_digits is not None:
            division = font_division_module(font)
            ligatures |= set(division.gdef_ligatures(div_digits, div_trim))
            marks |= set(division.gdef_marks())
        bases = set(glyph_order) - ligatures - marks - {constants.NOTDEF}
        record(results, label, "6 GDEF ligature class = dH*, ptH, padH, bq and the bx* row heads (generator sets)"
               + (" + the short tier's hd{t}*, hpt{t}, hpad{t}" if tiered else "")
               + (" + the used-up B digits mBd*" if mul_register.is_register() else ""),
               actual[GDEF_CLASS_LIGATURE] == ligatures,
               f"font {len(actual[GDEF_CLASS_LIGATURE])} glyphs, expected {len(ligatures)}")
        record(results, label, "6 GDEF mark class = combiningmark and "
               + ("the register's zero cell mZ" if mul_register.is_register()
                  else "the grid's blank upper / carry-save body cells"),
               actual[GDEF_CLASS_MARK] == marks, f"font {len(actual[GDEF_CLASS_MARK])} glyphs, expected {len(marks)}")
        record(results, label, "6 GDEF base class = every other glyph; .notdef and class 4 unassigned",
               actual[GDEF_CLASS_BASE] == bases and actual[0] == {constants.NOTDEF} and not actual[4],
               f"base {len(actual[GDEF_CLASS_BASE])} (expected {len(bases)}), unassigned={sorted(actual[0])}, "
               f"component class={len(actual[4])}")
        pattern_ligatures = {name for name in glyph_order if LIGATURE_NAME_PATTERN.match(name)
                             or (tiered and TIER_LIGATURE_NAME_PATTERN.match(name))
                             or (div_digits is not None and not serial and KDIV_LIGATURE_NAME_PATTERN.match(name))
                             or (div_trim and KDIV_TRIM_LIGATURE_NAME_PATTERN.match(name))
                             or (div_digits is not None and not serial and KDIV_SHARED_LIGATURE_NAME_PATTERN.match(name))
                             or (serial and SERIAL_LIGATURE_NAME_PATTERN.match(name))}
        pattern_marks = {name for name in glyph_order if MARK_NAME_PATTERN.match(name)
                         or (div_digits is not None and not serial and KDIV_MARK_NAME_PATTERN.match(name))
                         or (serial and SERIAL_MARK_NAME_PATTERN.match(name))}
        record(results, label, "6 GDEF ligature and mark classes equal the independent name-pattern derivation",
               actual[GDEF_CLASS_LIGATURE] == pattern_ligatures and actual[GDEF_CLASS_MARK] == pattern_marks,
               f"patterns give {len(pattern_ligatures)} ligatures / {len(pattern_marks)} marks")
    except Exception as error:
        raise RuntimeError(f"check_gdef({label}) failed: {error}") from error


def check_rtl_scripts(results, label, style, font):
    """Check 7: Strict has an empty ScriptRecord for every RTL script tag; Regular and LCD have none.

    Args:
        results: list collecting results.
        label: font label.
        style: font style.
        font: TTFont.
    """
    try:
        script_records = {script_record.ScriptTag: script_record.Script
                         for script_record in font[TABLE_GSUB].table.ScriptList.ScriptRecord}
        rtl_present = [tag for tag in constants.RTL_SCRIPT_TAGS if tag in script_records]
        if style == constants.STYLE_STRICT:
            not_empty = []
            for tag in constants.RTL_SCRIPT_TAGS:
                script = script_records.get(tag)
                default = getattr(script, "DefaultLangSys", None)
                if (script is None or default is None or default.FeatureIndex or script.LangSysRecord
                        or default.ReqFeatureIndex != constants.NO_REQUIRED_FEATURE):
                    not_empty.append(tag)
            record(results, label, "7 Strict: empty ScriptRecord for every RTL script tag (D41)",
                   not not_empty and len(rtl_present) == len(constants.RTL_SCRIPT_TAGS),
                   f"{len(rtl_present)}/{len(constants.RTL_SCRIPT_TAGS)} present, not empty or missing: {not_empty}")
            computing = [tag for tag, script in script_records.items()
                         if tag not in constants.RTL_SCRIPT_TAGS and script.DefaultLangSys.FeatureIndex]
            record(results, label, "7 Strict still computes in DFLT and latn", sorted(computing) == ["DFLT", "latn"],
                   f"scripts with features={sorted(computing)}")
        else:
            record(results, label, "7 no RTL script tag registered (Regular and LCD compute there)", not rtl_present,
                   f"scripts={sorted(script_records)}")
    except Exception as error:
        raise RuntimeError(f"check_rtl_scripts({label}) failed: {error}") from error


def check_woff2_round_trip(results, style, ttf_font, woff2_font):
    """Check the WOFF2 decodes to the same tables as the TTF (the checks above run on both).

    Args:
        results: list collecting results.
        style: font style.
        ttf_font: TTFont read from the TTF.
        woff2_font: TTFont read from the WOFF2.
    """
    try:
        label = f"{style}/{SOURCE_WOFF2} vs {SOURCE_TTF}"
        differing = [tag for tag in WOFF2_BYTE_IDENTICAL_TABLES
                     if (tag in ttf_font) != (tag in woff2_font)
                     or (tag in ttf_font and ttf_font.reader[tag] != woff2_font.reader[tag])]
        record(results, label, "WOFF2 tables identical to the TTF's", not differing,
               f"byte-compared {WOFF2_BYTE_IDENTICAL_TABLES}; differing={differing}")
        same_order = ttf_font.getGlyphOrder() == woff2_font.getGlyphOrder()
        same_metrics = ttf_font[TABLE_HMTX].metrics == woff2_font[TABLE_HMTX].metrics
        record(results, label, "WOFF2 glyph order and hmtx metrics equal the TTF's", same_order and same_metrics,
               f"glyph order equal={same_order}, hmtx equal={same_metrics}")
    except Exception as error:
        raise RuntimeError(f"check_woff2_round_trip({style}) failed: {error}") from error


def check_lcd_equals_regular(results, fonts):
    """Check 8: LCD's GSUB, GDEF and cmap are byte-identical to Regular's.

    Args:
        results: list collecting results.
        fonts: {(style, source): TTFont}.
    """
    try:
        for source in SOURCES:
            regular = fonts[(constants.STYLE_REGULAR, source)]
            lcd = fonts[(constants.STYLE_LCD, source)]
            label = f"{constants.STYLE_LCD}/{source} vs {constants.STYLE_REGULAR}"
            sizes = {tag: len(regular.reader[tag]) for tag in LCD_IDENTICAL_TABLES}
            differing = [tag for tag in LCD_IDENTICAL_TABLES if regular.reader[tag] != lcd.reader[tag]]
            record(results, label, "8 GSUB, GDEF and cmap are byte-identical (LCD shapes like Regular)", not differing,
                   f"bytes {sizes}; differing={differing}")
            record(results, label, "8 glyph order is identical", regular.getGlyphOrder() == lcd.getGlyphOrder(),
                   f"{len(regular.getGlyphOrder())} glyphs")
    except Exception as error:
        raise RuntimeError(f"check_lcd_equals_regular failed: {error}") from error


def check_sanitizer(results, style):
    """Check 9: the sanitizer budget (measure_sanitizer_budget.find_drop_point) is under 25%.

    Args:
        results: list collecting results.
        style: font style.
    """
    try:
        path = artefact_paths(style)[SOURCE_TTF]
        label = f"{style}/{SOURCE_TTF}"
        drop_copies = sanitizer_budget.find_drop_point(path)
        if drop_copies is None:
            record(results, label, f"9 sanitizer budget under {SANITIZER_LIMIT_PERCENT}%", True,
                   f"GSUB survives {sanitizer_budget.SEARCH_UPPER_BOUND} extra full walks: under "
                   f"{100.0 / sanitizer_budget.SEARCH_UPPER_BOUND:.2f}% (upper bound)")
            return
        percent = 100.0 / drop_copies
        record(results, label, f"9 sanitizer budget under {SANITIZER_LIMIT_PERCENT}%", percent < SANITIZER_LIMIT_PERCENT,
               f"{percent:.2f}% of the binding limit (GSUB dropped after {drop_copies} extra full aliased walks; "
               f"this measure is HarfBuzz via uharfbuzz)")
    except Exception as error:
        raise RuntimeError(f"check_sanitizer({style}) failed: {error}") from error


def worst_version_matrix_percent():
    """Return the worst per-version sanitizer percent recorded by test_hb_versions (None if no report).

    The report is context for check 9 only; it is not asserted here.
    """
    try:
        if not os.path.exists(HB_VERSIONS_REPORT_PATH):
            return None
        with open(HB_VERSIONS_REPORT_PATH, encoding="utf-8") as report_file:
            worst = json.load(report_file).get("worst_budget", {})
        return {os.path.basename(path): entry for path, entry in worst.items()}
    except Exception as error:
        raise RuntimeError(f"worst_version_matrix_percent failed: {error}") from error


def report_lookups(results, label, font):
    """Check 10: report subtables, flags and types per top-level lookup and the GSUB size.

    Only the static subtable count against the sanitizer cap is asserted.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
    """
    try:
        names = top_level_names(font)
        lookups = font[TABLE_GSUB].table.LookupList.Lookup
        total_subtables = sum(lookup.SubTableCount for lookup in lookups)
        gsub_bytes = len(font.reader[TABLE_GSUB])
        per_lookup = {}
        if names is not None:
            per_lookup = {name: {"index": index, "type": inner_type(lookups[index]),
                                 "subtables": lookups[index].SubTableCount, "flag": lookups[index].LookupFlag}
                          for name, index in names.items()}
        summary = ", ".join(f"{name}={entry['subtables']}" for name, entry in per_lookup.items())
        record(results, label, "10 subtable count under the sanitizer cap (per-lookup counts reported)",
               total_subtables <= constants.HB_SANITIZE_MAX_SUBTABLES,
               f"{total_subtables} subtables in {len(lookups)} lookups (cap {constants.HB_SANITIZE_MAX_SUBTABLES}), "
               f"GSUB {gsub_bytes} bytes; top-level subtables: {summary}")
        results[-1]["lookups"] = per_lookup
        results[-1]["gsub_bytes"] = gsub_bytes
        results[-1]["total_subtables"] = total_subtables
    except Exception as error:
        raise RuntimeError(f"report_lookups({label}) failed: {error}") from error


def check_shaping_sanity(results, style):
    """Check 11: a tiny shaping sample (HarfBuzz via uharfbuzz) shows the expected result glyphs.

    Args:
        results: list collecting results.
        style: font style.
    """
    try:
        import uharfbuzz

        label = f"{style}/{SOURCE_TTF}"
        with open(artefact_paths(style)[SOURCE_TTF], "rb") as font_file:
            font = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        buffer = uharfbuzz.Buffer()
        buffer.add_str(SANITY_TEXT)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, {})
        id_names = constants.load_glyph_id_names(artefact_paths(style)[SOURCE_TTF])
        shown = [constants.glyph_name_for_id(info.codepoint, font.glyph_to_string(info.codepoint), id_names)
                 for info in buffer.glyph_infos]
        visible = [name for name in shown if name.startswith(SANITY_RESULT_PREFIX)]
        record(results, label, f"11 sanity: '{SANITY_TEXT.strip()}' shapes to {''.join(SANITY_RESULT_GLYPHS)}",
               visible == SANITY_RESULT_GLYPHS, f"result glyphs {visible or NO_RESULTS_ANYWHERE} from {len(shown)} glyphs")
    except Exception as error:
        raise RuntimeError(f"check_shaping_sanity({style}) failed: {error}") from error


def main(argv=None):
    """Run every check on every font, print PASS/FAIL lines, write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        tiers_dir = arguments.tiers_dir or constants.TIERS_DIR
        styles = tuple(configure_tiers(tiers_dir))
        if tiers_dir is None and styles != STYLES:
            raise RuntimeError(f"shipped fonts missing: only {styles} built")
        report_path = arguments.report or (REPORT_PATH if tiers_dir is None else REPORT_PATH_TIERS)
        results = []
        fonts = {}
        for style in styles:
            stats = load_stats(style)
            for source in SOURCES:
                fonts[(style, source)] = load_font(style, source)
                label = f"{style}/{source}"
                font = fonts[(style, source)]
                check_qmark_build(results, label, style, font)
                check_div_build(results, label, style, font)
                check_features(results, label, font)
                check_lookup_order(results, label, font)
                check_tables(results, label, style, font, stats)
                check_advances(results, label, style, font, stats)
                check_export_names(results, label, style, source, stats)
                check_wildcard_ranges(results, label, style, font)
                check_gdef(results, label, font)
                check_rtl_scripts(results, label, style, font)
                if source == SOURCE_TTF:
                    report_lookups(results, label, font)
            check_woff2_round_trip(results, style, fonts[(style, SOURCE_TTF)], fonts[(style, SOURCE_WOFF2)])
        if constants.STYLE_LCD in styles:
            check_lcd_equals_regular(results, fonts)
        for style in styles:
            check_apple_font_validator(results, style)
            check_shaping_sanity(results, style)
            if not arguments.skip_sanitizer:
                check_sanitizer(results, style)
        failures = [entry for entry in results if entry["status"] == STATUS_FAIL]
        report = {
            "checks": len(results), "passed": len(results) - len(failures), "failed": len(failures),
            "sanitizer_limit_percent": SANITIZER_LIMIT_PERCENT,
            "version_matrix_worst_budget_for_context": worst_version_matrix_percent(),
            "results": results,
        }
        report["tier1_digits"] = TIERS_BUILD[KEY_TIER1_DIGITS]
        if TIERS_BUILD[KEY_TIERS_DIR] is not None:
            report["tiers_dir"] = TIERS_BUILD[KEY_TIERS_DIR]
        os.makedirs(os.path.dirname(os.path.abspath(report_path)), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=2)
        verdict = STATUS_PASS if not failures else STATUS_FAIL
        print(f"[invariants] {verdict}: {report['passed']}/{report['checks']} checks passed, {len(failures)} failed")
        for entry in failures:
            print(f"  FAILED [{entry['font']}] {entry['check']}: {entry['detail']}")
        return 1 if failures else 0
    except Exception as error:
        raise RuntimeError(f"test_invariants main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
