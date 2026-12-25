#!/usr/bin/env python3
"""Forced-abort test (decision D33): a HarfBuzz budget abort must never produce a wrong answer.

Usage:
    python3 tests/test_abort_safety.py [--style Regular|Strict] [--sweep 600] [--control]

HarfBuzz charges "ops" for every successful context match and nested call. When the budget
(max(4096 x input length, 65536) in HarfBuzz 12.0-15.1) runs out, hb_shape_full() fails, every
later FORWARD lookup does nothing, but Type 8 lookups still run and substitutions already made in
place stay. A font is
    abort-exact   if every aborted shaping still shows the correct result,
    fail-closed   if it shows the correct result or no result at all,
    unsafe        if some abort shows a wrong result.

Sweep (D46): each line is swept over EVERY lookup of the pipeline, not just the last ones. Truncated copies
of the font (the first k lookups of rlig) give, for every k, the smallest burner count that aborts; from
those thresholds the lookup running at each abort is known, the burner counts from the first abort up to
the count where the burners alone exhaust the budget are sampled (at most SAMPLES_PER_LOOKUP per lookup),
and 10 more "fine" burner groups (cv14..cv23, matching only a trailing '~') place extra aborts inside the
lookups that cost less than one coarse burner step. The report lists the hits per lookup; every long
line must hit each lookup that charges ops for it (a lookup the fine search shows to be free for
that line is reported as zero-cost instead; front end, the heavy lookups of its operators, ZEROS
and SEAL when a result shows). The v1 control keeps the original sweep.

Method: a test copy of the font gets BURNER passes in front of the whole pipeline. Each burner
pass is a chain lookup that matches every glyph and calls an identity lookup, so it costs a fixed
number of ops per glyph and changes nothing. The burners are split into 13 groups of 1, 2, 4, ...,
4096 aliased passes, each group under its own feature cv01..cv13 (not ss01: that is the bead display, D39), so ONE compiled font can burn any
number B = 0..8191 of passes just by switching features on. For every test line we find the
largest B without an abort (binary search), then sweep B upward: each step moves the abort point
a few ops earlier through the pipeline, from REVEAL back to the burners themselves. Every output
is classified as CORRECT (the oracle's rendering), NO RESULT (exactly the typed text), PARTIAL
(every expression shows either its exact result or no result, at least one of each), PENDING
(as PARTIAL, but at least one expression shows pending blocks, D50) or WRONG (any other output,
i.e. some expression shows digits that are not its result). Classification is per expression
(v2, decision D37): an abort inside SEAL, which since D36 walks every result rod, seals the
expressions left of the abort point and none to its right, so a line of several expressions can
legitimately end up PARTIAL; fail-closed means no expression is ever WRONG.

Pending blocks (D50): a sealed result glyph that REVEAL has not uncovered draws a solid block. The
pending forms of a result R of k glyphs are m blocks followed by the last k-m glyphs of R
(1 <= m <= k: REVEAL stopped inside R) and m blocks alone (1 <= m < k: SEAL stopped inside R).
Only HarfBuzz >= 15.2 can leave a block (it stops Type 8 passes at an abort); this test runs on
uharfbuzz, and on a version before 15.2 any PENDING outcome is a failure: REVEAL must uncover or
re-hide every sealed glyph there. tests/test_abort_engines.py runs the per-op sweep on the real
engine versions, 15.2.0 included.

Division (D55, v2.1): the corpus holds exact decimal divisions with a repetend (`22/7=`, `1/7=`, `10/3=`,
a 20-digit dividend by 7). A barred digit is ONE glyph (decoded as the digit + U+0305), so pending forms
are cut by glyph, not by character: `22/7=` can show blocks followed by `5\u03057\u0305`, never `3.1`
without its bars (a sealed barred digit draws a block, a revealed one always shows its bar). Every
division line is also swept with ss02 on (the remainder form, chosen on the still hidden result before
SEAL): an expression then shows the remainder form, nothing, or the remainder form's pending forms; the
decimal, or any mixture of the two forms, is WRONG.

`=?` (v3 item 2.8, D57: a font whose display map lists `=?` glyphs, the default since v3.0): every shaping
is also decoded with the `=?` glyphs marked, and every '=' of the line gets a state (qmark_states). The
outcome classes above are computed exactly as before, on the text without the marks. Per expression of the
Oracle: result_plain (its result, a plain '='), result_marked (`=?` and its full, correct result: harmless),
pending_marked (`=?` and blocks), no_result_marked (`=?`, nothing: the signal works), no_result_unmarked (a
bare '=', nothing: a gap, counted per lookup), and MISLEADING (a plain '=' next to blocks). Per recognised
'=' without a result (Oracle.unfinished_equals): unfinished_marked or unfinished_unmarked (a gap). Any other
'=' drawn as `=?` is a FALSE_MARK. MISLEADING and FALSE_MARK fail the test; the clean shaping must match
the marked Oracle exactly. The corpus gains QMARK lines (written answers, dates, over-limit operands).

--control runs the same sweep on the v1 build from before this rework (results revealed by the
Type 8 RIPPLE pass and finished by forward passes), which is expected to be UNSAFE: it shows the
test can detect the failure it looks for.
"""

import argparse
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fontTools.ttLib import TTFont  # noqa: E402
from fontTools.ttLib.tables import otTables  # noqa: E402

import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
import testpool  # noqa: E402
from testlib import constants  # noqa: E402

BURNER_GROUP_COUNT = 13
BURNER_FEATURE_PREFIX = "cv"
EXTENSION_TYPE = constants.EXTENSION_LOOKUP_TYPE
CHAIN_CONTEXT_TYPE = 6
CONTEXT_TYPE = 5
DEFAULT_SWEEP = 600
MINIMUM_LINE_LENGTH = 8
# Sweep design (D46): every line is swept from its first abort (the burners just exhaust the budget
# as the last lookup runs) up to the burner count at which the burners ALONE exhaust it (the
# pipeline never starts), so no step is spent where nothing of the font is tested. The lookup
# running at each abort is found from fonts truncated to their first k lookups, and the fine burners
# place extra abort points inside the lookups that cost less than one coarse step.
BURNER_LIMIT = 2 ** BURNER_GROUP_COUNT - 1
BURNER_MARGIN = 2
# FINE burners (D46): burners that match ONE glyph (the trailing '~' of every swept line), so each costs
# a couple of ops instead of a couple of ops per glyph. They move an abort point by a few ops, which
# reaches lookups that cost less than one coarse burner step (e.g. FETCH_1 of a 169-digit line).
FINE_GROUP_COUNT = 10
FINE_LIMIT = 2 ** FINE_GROUP_COUNT - 1
FINE_GLYPH = "asciitilde"
FINE_CHAR = "~"
# At most this many coarse burner counts are run per lookup and line (evenly spaced, both ends included).
SAMPLES_PER_LOOKUP = 32
FINE_IF_STEPS_AT_MOST = 2
LONG_LINE_LENGTH = 20
# x with a B of 2 or more digits builds more than one grid row, so MUL_FILL_A and MUL_CSA charge ops.
MULTI_DIGIT_MULTIPLIER = re.compile("[" + re.escape(testlib.MUL_OPERATORS) + "][0-9]{2,}")
# v4 register builds (D67, research/v4-mul-register.md): every x line loads A (MUL_LOAD_A) and runs place 0
# (MUL_XB_0, MUL_ACC_0); a B of 2 or more digits runs place 1 too (MUL_SHIFT_1, MUL_XB_1, MUL_ACC_1).
REGISTER_HIT_LOOKUPS = (constants.LOOKUP_MULR_LOAD_A,) + constants.mul_register_place_lookups(0)
REGISTER_MULTI_DIGIT_HIT_LOOKUPS = constants.mul_register_place_lookups(1)
LOOKUP_BURNERS = "burners"
FEATURE_RLIG = constants.FEATURE_TAGS[0]
ALWAYS_HIT_LOOKUPS = (constants.LOOKUP_GLUE, constants.LOOKUP_TAG, constants.LOOKUP_CONFIRM)
RESULT_HIT_LOOKUPS = (constants.LOOKUP_ZEROS, constants.LOOKUP_SEAL)
OPERATOR_HIT_LOOKUPS = (
    # + - chains (D-CHAIN): the first operand read and the carry normalization charge every chain line.
    (testlib.ADD_SUB_OPERATORS, (constants.LOOKUP_FETCH_PASSES[0], constants.LOOKUP_NORMALIZE)),
    (testlib.MUL_OPERATORS, (constants.LOOKUP_MUL_FILL_A0, constants.LOOKUP_MUL_READ)),
    (testlib.DIV_OPERATORS, (constants.LOOKUP_COPY_A, constants.LOOKUP_LOCAL)),
)
OUTCOME_CORRECT = "correct"
OUTCOME_NO_RESULT = "no_result"
OUTCOME_PARTIAL = "partial"
OUTCOME_PENDING = "pending"
OUTCOME_WRONG = "WRONG"
OUTCOMES = (OUTCOME_CORRECT, OUTCOME_NO_RESULT, OUTCOME_PARTIAL, OUTCOME_PENDING, OUTCOME_WRONG)
# `=?` states of one '=' (v3 item 2.8, D57; see the module docstring).
QMARK_RESULT_PLAIN = "result_plain"
QMARK_RESULT_MARKED = "result_marked"
QMARK_PENDING_MARKED = "pending_marked"
QMARK_NO_RESULT_MARKED = "no_result_marked"
QMARK_NO_RESULT_UNMARKED = "no_result_unmarked"
QMARK_UNFINISHED_MARKED = "unfinished_marked"
QMARK_UNFINISHED_UNMARKED = "unfinished_unmarked"
QMARK_MISLEADING = "MISLEADING"
QMARK_FALSE_MARK = "FALSE_MARK"
QMARK_STATES = (QMARK_RESULT_PLAIN, QMARK_RESULT_MARKED, QMARK_PENDING_MARKED, QMARK_NO_RESULT_MARKED,
                QMARK_NO_RESULT_UNMARKED, QMARK_UNFINISHED_MARKED, QMARK_UNFINISHED_UNMARKED, QMARK_MISLEADING,
                QMARK_FALSE_MARK)
QMARK_FAILURES = (QMARK_MISLEADING, QMARK_FALSE_MARK)
QMARK_GAPS = (QMARK_NO_RESULT_UNMARKED, QMARK_UNFINISHED_UNMARKED)
FORM_RESULT = "result"
FORM_PENDING = "pending"
FORM_NONE = "none"
REMAINDER_FORM_FEATURES = {constants.REMAINDER_FORM_FEATURE_TAG: True}
REMAINDER_FORM_LABEL = " [ss02]"
# Negative control: the pre-rework v1 font (no SEAL/REVEAL), kept as a test fixture.
CONTROL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "v1-control")
CONTROL_FONT = os.path.join(CONTROL_DIR, "GlyphCalc-v1-Regular.ttf")
CONTROL_DISPLAY = os.path.join(CONTROL_DIR, "GlyphCalc-v1-Regular.display.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default=constants.STYLE_REGULAR)
        parser.add_argument("--sweep", type=int, default=DEFAULT_SWEEP,
                            help="--control only: burner counts tested above the first abort (the shipped fonts are swept "
                                 "from the first abort to the burner-only threshold, D46)")
        parser.add_argument("--control", action="store_true", help="run on the pre-rework v1 font instead")
        parser.add_argument("--font", default=None, help="sweep this TTF instead of the style's (with --display)")
        parser.add_argument("--display", default=None, help="display map of --font")
        parser.add_argument("--report", default=None)
        testpool.add_jobs_argument(parser)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def inner_subtables(lookup):
    """Return the real subtables of a lookup (unwrapping Extension subtables).

    Args:
        lookup: otTables.Lookup.
    """
    try:
        if lookup.LookupType == EXTENSION_TYPE:
            return [(subtable.ExtensionLookupType, subtable.ExtSubTable) for subtable in lookup.SubTable]
        return [(lookup.LookupType, subtable) for subtable in lookup.SubTable]
    except Exception as error:
        raise RuntimeError(f"inner_subtables failed: {error}") from error


def substitution_records(lookup_type, subtable):
    """Return every SubstLookupRecord of a (chain) context subtable.

    Args:
        lookup_type: real lookup type (5 or 6, else nothing is returned).
        subtable: the subtable object.
    """
    try:
        if lookup_type not in (CONTEXT_TYPE, CHAIN_CONTEXT_TYPE):
            return []
        records = list(getattr(subtable, "SubstLookupRecord", None) or [])
        for rule_set_name, rule_name in (("ChainSubRuleSet", "ChainSubRule"), ("ChainSubClassSet", "ChainSubClassRule"),
                                         ("SubRuleSet", "SubRule"), ("SubClassSet", "SubClassRule")):
            for rule_set in getattr(subtable, rule_set_name, None) or []:
                for rule in getattr(rule_set, rule_name, None) or [] if rule_set is not None else []:
                    records.extend(getattr(rule, "SubstLookupRecord", None) or [])
        return records
    except Exception as error:
        raise RuntimeError(f"substitution_records failed: {error}") from error


def make_identity_lookup(glyph_order):
    """Return a Type 1 lookup mapping every glyph to itself.

    Args:
        glyph_order: list of all glyph names.
    """
    try:
        single = otTables.SingleSubst()
        single.Format = 2
        single.mapping = {glyph_name: glyph_name for glyph_name in glyph_order}
        lookup = otTables.Lookup()
        lookup.LookupType = 1
        lookup.LookupFlag = 0
        lookup.SubTable = [single]
        lookup.SubTableCount = 1
        return lookup
    except Exception as error:
        raise RuntimeError(f"make_identity_lookup failed: {error}") from error


def make_burner_lookup(glyph_order, identity_index, matched_glyphs=None):
    """Return a chain lookup that matches any glyph and calls the identity lookup (a no-op that costs ops).

    Args:
        glyph_order: list of all glyph names.
        identity_index: LookupList index of the identity lookup.
        matched_glyphs: glyphs the burner matches (None: every glyph).
    """
    try:
        coverage = otTables.Coverage()
        coverage.glyphs = list(glyph_order if matched_glyphs is None else matched_glyphs)
        record = otTables.SubstLookupRecord()
        record.SequenceIndex = 0
        record.LookupListIndex = identity_index
        chain = otTables.ChainContextSubst()
        chain.Format = 3
        chain.BacktrackCoverage = []
        chain.InputCoverage = [coverage]
        chain.LookAheadCoverage = []
        chain.SubstLookupRecord = [record]
        chain.BacktrackGlyphCount = 0
        chain.InputGlyphCount = 1
        chain.LookAheadGlyphCount = 0
        chain.SubstCount = 1
        lookup = otTables.Lookup()
        lookup.LookupType = CHAIN_CONTEXT_TYPE
        lookup.LookupFlag = 0
        lookup.SubTable = [chain]
        lookup.SubTableCount = 1
        return lookup
    except Exception as error:
        raise RuntimeError(f"make_burner_lookup failed: {error}") from error


def build_burner_font(font_path, lookup_limit=None):
    """Return the bytes of a copy of the font with 13 feature-switchable burner groups in front.

    Args:
        font_path: path of the TTF to instrument.
        lookup_limit: keep only the first k lookups of rlig (None: all); used to find which lookup
            is running when an abort hits.
    """
    try:
        font = testlib.open_font(font_path)
        if lookup_limit is not None:
            for feature_record in font["GSUB"].table.FeatureList.FeatureRecord:
                if feature_record.FeatureTag == FEATURE_RLIG:
                    feature_record.Feature.LookupListIndex = feature_record.Feature.LookupListIndex[:lookup_limit]
                    feature_record.Feature.LookupCount = len(feature_record.Feature.LookupListIndex)
        glyph_order = font.getGlyphOrder()
        gsub = font["GSUB"].table
        old_lookups = list(gsub.LookupList.Lookup)
        burner_total = 2 ** BURNER_GROUP_COUNT - 1
        fine_total = 2 ** FINE_GROUP_COUNT - 1
        shift = 1 + burner_total + fine_total
        for lookup in old_lookups:
            for lookup_type, subtable in inner_subtables(lookup):
                for record in substitution_records(lookup_type, subtable):
                    record.LookupListIndex += shift
        for feature_record in gsub.FeatureList.FeatureRecord:
            feature_record.Feature.LookupListIndex = [index + shift for index in feature_record.Feature.LookupListIndex]
            feature_record.Feature.LookupCount = len(feature_record.Feature.LookupListIndex)
        burner = make_burner_lookup(glyph_order, 0)
        fine_burner = make_burner_lookup(glyph_order, 0, [FINE_GLYPH] if FINE_GLYPH in glyph_order else glyph_order[:1])
        gsub.LookupList.Lookup = ([make_identity_lookup(glyph_order)] + [burner] * burner_total
                                  + [fine_burner] * fine_total + old_lookups)
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        next_burner_index = 1
        new_feature_indices = []
        for group_index in range(BURNER_GROUP_COUNT + FINE_GROUP_COUNT):
            group_size = 2 ** (group_index if group_index < BURNER_GROUP_COUNT else group_index - BURNER_GROUP_COUNT)
            feature = otTables.Feature()
            feature.FeatureParams = None
            feature.LookupListIndex = list(range(next_burner_index, next_burner_index + group_size))
            feature.LookupCount = group_size
            next_burner_index += group_size
            feature_record = otTables.FeatureRecord()
            feature_record.FeatureTag = f"{BURNER_FEATURE_PREFIX}{group_index + 1:02d}"
            feature_record.Feature = feature
            new_feature_indices.append(len(gsub.FeatureList.FeatureRecord))
            gsub.FeatureList.FeatureRecord.append(feature_record)
        gsub.FeatureList.FeatureCount = len(gsub.FeatureList.FeatureRecord)
        for script_record in gsub.ScriptList.ScriptRecord:
            language_systems = [script_record.Script.DefaultLangSys] + [
                record.LangSys for record in script_record.Script.LangSysRecord]
            for language_system in language_systems:
                if language_system is None:
                    continue
                language_system.FeatureIndex = list(language_system.FeatureIndex) + new_feature_indices
                language_system.FeatureCount = len(language_system.FeatureIndex)
        output = io.BytesIO()
        font.save(output)
        return output.getvalue()
    except Exception as error:
        raise RuntimeError(f"build_burner_font({font_path}, {lookup_limit}) failed: {error}") from error


def burner_features(burner_count, fine_count=0):
    """Return the feature dict that switches on exactly ``burner_count`` coarse and ``fine_count`` fine burner passes.

    Args:
        burner_count: 0 .. 2**BURNER_GROUP_COUNT - 1 (each pass costs ops on every glyph).
        fine_count: 0 .. 2**FINE_GROUP_COUNT - 1 (each pass costs ops on the trailing '~' only).
    """
    try:
        features = {f"{BURNER_FEATURE_PREFIX}{group_index + 1:02d}": bool(burner_count >> group_index & 1)
                    for group_index in range(BURNER_GROUP_COUNT)}
        features.update({f"{BURNER_FEATURE_PREFIX}{BURNER_GROUP_COUNT + group_index + 1:02d}": bool(fine_count >> group_index & 1)
                         for group_index in range(FINE_GROUP_COUNT)})
        return features
    except Exception as error:
        raise RuntimeError(f"burner_features failed: {error}") from error


def grid_division_lines(max_digits, prefix):
    """Return the v3 multi-digit division lines (research/v3-div-v2.md) for a font whose display map
    names K >= 2: B of 2..K digits, B = 0, the widest A, leading remainder zeros (ss02), decimals that
    are cut (`1/97=`, `1/81=`), end (`17/50=`) or repeat (`1/12=`), several per line.

    Args:
        max_digits: OperandWidths (K is ``.divisor``).
        prefix: strict sentinel or nothing.
    """
    try:
        div_digits = getattr(max_digits, "divisor", 1)
        if div_digits < constants.KDIV_MIN_DIVISOR_DIGITS:
            return []
        longest = "9" * int(max_digits)
        widest_b = "9" * div_digits
        power_b = "1" + "0" * (div_digits - 1)
        bodies = ["1000/37=", "1/10=", "84/12=", f"{longest}/{widest_b}=", f"{longest}÷{power_b}=",
                  f"12345678901234567890/{'7' * div_digits}=", f"5/{'0' * div_digits}=", f"{power_b}1/{power_b}=",
                  "007/03=", "1/97=", "1/12=", "17/50=", "1/81="]
        lines = [prefix + body for body in bodies]
        lines.append(f"{prefix}1000/37= {prefix}22/7= {prefix}129+871= {prefix}84/12= {prefix}1/10=")
        lines.append(f"{prefix}1/97= {prefix}1/12= {prefix}1000/37=")
        # v3.0: the grid next to the long tier, `=?` and a typed U+2026.
        lines += testlib.grid_interaction_lines(max_digits, prefix)
        return lines
    except Exception as error:
        raise RuntimeError(f"grid_division_lines failed: {error}") from error


def test_lines(max_digits, prefix, addsub_digits=None, tier1_digits=None):
    """Return representative lines: every operator, maximum lengths, negatives, several per line.

    Short lines are padded with trailing spaces so the burner groups can exhaust the budget.

    Args:
        max_digits: N.
        prefix: strict sentinel or nothing.
        addsub_digits: W; when given, also add the W-digit + and - lines and a multi-expression
            W-digit line (D46). None for the v1 control, which has no such widths.
        tier1_digits: W1 of a tiered-rod prototype build (research/v3-tiers-v2.md): adds lines whose
            operands sit on both sides of the tier boundary. None for main's fonts (no extra lines).
    """
    try:
        longest = "9" * max_digits
        power = "1" + "0" * (max_digits - 1)
        bodies = [
            "129+871=", "3-5=", "1\u22122=", "12\u00d79=", "17/5=", "7\u00f70=", "1+1=",
            f"{longest}+{longest}=", f"{longest}+1=", f"1-{longest}=", f"{power}-1=", f"{longest}-{power}=",
            f"{longest}*9=", f"{longest}\u00d77=", f"{longest}/7=", f"{power}\u00f79=",
            "12345678901234567890-98765432109876543210=", "98765432109876543210/3=",
            # v2 syntax (D-SYNTAX): decimals, a negative first operand, chains of up to M = 4 operands.
            "1.5+2.25=", "-3+5=", "0.5-0.5=", "-1.25-0.75=", "10\u22122\u22123=", "1-2+3-4=", "1+2+3+4=",
            # v2.1 exact decimal division (D55): repetends of 6, 1 and 1 barred digits, a pre-period, a
            # terminating fraction, and a 20-digit dividend whose result ends in a 6-digit repetend.
            "22/7=", "1/7=", "10/3=", "1/6=", "7/8=", f"{longest}\u00f77=", f"{power}/7=",
            f"-{longest}.99999999-{longest}.99999999+{longest}.5\u2212{power}.00000001=",
            f"{longest}.99999999+0.00000001=",
        ]
        # RT5-B1 (D54): in Regular a signed chain needs a space before it inside the run.
        signed_prefix = prefix or constants.CHAR_SPACE
        lines = [(signed_prefix if body.startswith(tuple(constants.LEADING_SIGN_CHARS)) else prefix) + body
                 for body in bodies]
        lines.append(f"{prefix}129+871= {prefix}3-5= {prefix}12\u00d79= {prefix}17/5=")
        lines.append(f"{prefix}22/7= {prefix}1/7= {prefix}10/3= {prefix}7/8= {prefix}15/5=")
        lines.append(f"{prefix}{longest}+{longest}= {prefix}{longest}*9= {prefix}1-{longest}=")
        lines.append(f"{prefix}1.5+2= {prefix}-3+5= {prefix}1-2+3-4= {prefix}0.1+0.2=")
        # The multiplication grid (D43): full N x N, the 2N-digit product, B too long, several grids.
        half = "7" * (max_digits // 2)
        lines += [f"{prefix}{longest}\u00d7{longest}=", f"{prefix}1\u00d7{longest}=", f"{prefix}512*512=",
                  f"{prefix}{half}\u00d7{half}9=", f"{prefix}1\u00d7{longest}9=",
                  f"{prefix}3\u00d77= {prefix}45\u00d767= {prefix}891\u00d7234= {prefix}5678*9012="]
        if addsub_digits is not None:
            wide = "9" * addsub_digits
            wide_low = "1" * addsub_digits
            lines += [f"{prefix}{wide}+{wide}=", f"{prefix}{wide}-{wide_low}=", f"{prefix}{wide_low}-{wide}=",
                      f"{prefix}{wide}+1= {prefix}{wide_low}-{wide_low}= {prefix}{wide}+{wide}=",
                      # A W-digit four-operand chain with a sign and full fractions (D-SYNTAX / D-CHAIN).
                      f"{prefix}-{wide}.99999999+{wide_low}.5\u2212{wide}+{wide_low}.00000001="]
        if tier1_digits is not None:
            # Tiered rods: a carry into the short top rod, borrows across the boundary, a long middle
            # operand of a chain, a long decimal, a long signed first operand, short and long together.
            signed_prefix = prefix or constants.CHAR_SPACE
            short_top = "9" * tier1_digits
            just_long = "1" + "0" * tier1_digits
            long_nines = "9" * (tier1_digits + 1)
            lines += [f"{prefix}{short_top}+1=", f"{prefix}{just_long}-1=", f"{prefix}1-{just_long}=",
                      f"{prefix}1+{long_nines}+2\u22123=", f"{prefix}{long_nines}.5+0.5=",
                      f"{signed_prefix}-{'9' * (tier1_digits + 2)}+1=",
                      f"{prefix}1+1= {prefix}{long_nines}+1= {prefix}2-3= {prefix}{short_top}+{short_top}="]
        lines += grid_division_lines(max_digits, prefix)
        return [line.ljust(MINIMUM_LINE_LENGTH) for line in lines]
    except Exception as error:
        raise RuntimeError(f"test_lines failed: {error}") from error


def qmark_lines(max_digits, prefix, addsub_digits):
    """Return the extra corpus lines of a `=?` font (v3 item 2.8): written answers, dates and other '=' that
    must never be marked, next to over-limit operands that must be, and valid expressions.

    Args:
        max_digits: N.
        prefix: strict sentinel or nothing.
        addsub_digits: W.
    """
    try:
        too_wide = "9" * (addsub_digits + 1)
        too_long_b = "7" * (max_digits + 1)
        too_long_a = "8" * (max_digits + 1)
        lines = [f"{prefix}2+2=5 x1= 2024-12-23= 10-2-3= {prefix}129+871=",
                 f"{prefix}{too_wide}+1= {prefix}3\u00d7{too_long_b}= {prefix}{too_long_a}\u00d75= {prefix}12+30=",
                 f"{prefix}7-9=(-2) {prefix}1.5+2= {prefix}5*{too_long_b}= {prefix}22/7="]
        return [line.ljust(MINIMUM_LINE_LENGTH) for line in lines]
    except Exception as error:
        raise RuntimeError(f"qmark_lines failed: {error}") from error


def expression_forms(decoded, text, expressions):
    """Return what each Oracle expression shows in ``decoded`` (FORM_RESULT, FORM_PENDING or FORM_NONE), in the
    first match that matches_some_results would find (shown, then pending, then nothing), or None.

    Args:
        decoded: visible text without `=?` marks.
        text: the input line.
        expressions: oracle list of (end index after '=', result text), in order.
    """
    try:
        def match_from(expression_index, text_cursor, decoded_cursor):
            """Return the list of forms of the remaining expressions, or None."""
            try:
                if expression_index == len(expressions):
                    return [] if decoded[decoded_cursor:] == text[text_cursor:] else None
                end, result = expressions[expression_index]
                segment = text[text_cursor:end]
                if decoded[decoded_cursor:decoded_cursor + len(segment)] != segment:
                    return None
                after_segment = decoded_cursor + len(segment)
                if decoded[after_segment:after_segment + len(result)] == result:
                    rest = match_from(expression_index + 1, end, after_segment + len(result))
                    if rest is not None:
                        return [FORM_RESULT] + rest
                if decoded.startswith(constants.DISPLAY_PENDING, after_segment):
                    for form in pending_forms(result):
                        if decoded.startswith(form, after_segment):
                            rest = match_from(expression_index + 1, end, after_segment + len(form))
                            if rest is not None:
                                return [FORM_PENDING] + rest
                rest = match_from(expression_index + 1, end, after_segment)
                return None if rest is None else [FORM_NONE] + rest
            except Exception as inner_error:
                raise RuntimeError(f"match_from failed: {inner_error}") from inner_error

        return match_from(0, 0, 0)
    except Exception as error:
        raise RuntimeError(f"expression_forms failed: {error}") from error


def marked_equal_indexes(decoded_marked, text):
    """Return the indexes in ``text`` of the '=' that ``decoded_marked`` shows as `=?`.

    A result never holds '=', and the decoder shows every typed '=' as '=', so the k-th '=' of the decoded
    text is the k-th '=' of the input line.

    Args:
        decoded_marked: visible text with QMARK_SENTINEL after every `=?` glyph.
        text: the input line.
    """
    try:
        text_equals = [index for index, character in enumerate(text) if character == constants.CHAR_EQUAL]
        marked, equal_count = set(), 0
        for index, character in enumerate(decoded_marked):
            if character == constants.CHAR_EQUAL:
                equal_count += 1
            elif character == constants.QMARK_SENTINEL:
                if index == 0 or decoded_marked[index - 1] != constants.CHAR_EQUAL or equal_count > len(text_equals):
                    raise ValueError(f"a `=?` mark not right after an '=' in {decoded_marked!r}")
                marked.add(text_equals[equal_count - 1])
        return marked
    except Exception as error:
        raise RuntimeError(f"marked_equal_indexes failed: {error}") from error


def add_states_by_lookup(by_lookup, lookup_name, states):
    """Add one cut's per-'=' states under the lookup running at the cut (where `=?` lands, by lookup).

    Args:
        by_lookup: dict lookup name -> {state: count}, updated in place.
        lookup_name: the lookup at the cut (LOOKUP_BURNERS for a burner-only cut).
        states: {state: count} of one aborted shaping (qmark_states).
    """
    try:
        lookup_states = by_lookup.setdefault(lookup_name, {})
        for state, count in states.items():
            if count:
                lookup_states[state] = lookup_states.get(state, 0) + count
    except Exception as error:
        raise RuntimeError(f"add_states_by_lookup({lookup_name}) failed: {error}") from error


def qmark_states(decoded_marked, text, oracle):
    """Return {state: count} of every '=' of one shaping of a `=?` font (v3 item 2.8; module docstring).

    Lines classified WRONG are skipped by the caller (their expressions cannot be aligned).

    Args:
        decoded_marked: visible text with QMARK_SENTINEL after every `=?` glyph.
        text: the input line.
        oracle: testlib.Oracle.
    """
    try:
        states = dict.fromkeys(QMARK_STATES, 0)
        marked = marked_equal_indexes(decoded_marked, text)
        expressions = oracle.expressions(text)
        forms = expression_forms(decoded_marked.replace(constants.QMARK_SENTINEL, ""), text, expressions)
        if forms is None:
            raise ValueError(f"no alignment of {decoded_marked!r} with {text!r}")
        accounted = set()
        for (end, _result), form in zip(expressions, forms):
            equal_index = end - 1
            accounted.add(equal_index)
            is_marked = equal_index in marked
            if form == FORM_RESULT:
                state = QMARK_RESULT_MARKED if is_marked else QMARK_RESULT_PLAIN
            elif form == FORM_PENDING:
                state = QMARK_PENDING_MARKED if is_marked else QMARK_MISLEADING
            else:
                state = QMARK_NO_RESULT_MARKED if is_marked else QMARK_NO_RESULT_UNMARKED
            states[state] += 1
        for equal_index in oracle.unfinished_equals(text):
            accounted.add(equal_index)
            states[QMARK_UNFINISHED_MARKED if equal_index in marked else QMARK_UNFINISHED_UNMARKED] += 1
        states[QMARK_FALSE_MARK] += len(marked - accounted)
        return states
    except Exception as error:
        raise RuntimeError(f"qmark_states({text!r}) failed: {error}") from error


def visible_text(decoded, hidden_advances):
    """Return what a reader sees: hidden state glyphs (decoded as DISPLAY_UNFINISHED) are empty.

    Args:
        decoded: decoded text from testlib.decode_glyphs.
        hidden_advances: True if hidden glyphs advance (v1 control: they show as blank cells).
    """
    try:
        return decoded.replace(constants.DISPLAY_UNFINISHED, constants.CHAR_SPACE if hidden_advances else "")
    except Exception as error:
        raise RuntimeError(f"visible_text failed: {error}") from error


def pending_forms(result):
    """Return the pending forms of one result (D50): what an expression shows when SEAL or REVEAL
    stopped inside it on HarfBuzz >= 15.2.

    m blocks then the last k-m glyphs of the result (REVEAL stopped, 1 <= m <= k), and m blocks
    alone (SEAL stopped after sealing m glyphs, 1 <= m < k). Longest first. The cut marker of the v3
    prototype (CHAR_ELLIPSIS, the last unit of a cut decimal) is pending as DISPLAY_PENDING_CUT, never
    as a block.

    Args:
        result: the oracle's result text (testlib.result_units: one unit per result glyph, a barred
            digit being its digit + U+0305, D55).
    """
    try:
        units = testlib.result_units(result)
        pending = "".join(constants.DISPLAY_PENDING_CUT if unit == constants.CHAR_ELLIPSIS else constants.DISPLAY_PENDING
                          for unit in units)
        revealing = [pending[:count] + "".join(units[count:]) for count in range(1, len(units) + 1)]
        sealing = [pending[:count] for count in range(1, len(units))]
        return sorted(set(revealing + sealing), key=len, reverse=True)
    except Exception as error:
        raise RuntimeError(f"pending_forms({result!r}) failed: {error}") from error


def matches_some_results(decoded, text, expressions):
    """Return True if ``decoded`` is ``text`` with each expression's result either inserted
    exactly after its '=', left out (per-expression fail-closed, decision D37) or shown in one of
    its pending forms (D50).

    Args:
        decoded: visible text.
        text: the input line.
        expressions: oracle list of (end index after '=', result text), in order.
    """
    try:
        def match_from(expression_index, text_cursor, decoded_cursor):
            """Match the rest of the line from these positions, trying 'shown' then 'not shown'."""
            try:
                if expression_index == len(expressions):
                    return decoded[decoded_cursor:] == text[text_cursor:]
                end, result = expressions[expression_index]
                segment = text[text_cursor:end]
                if decoded[decoded_cursor:decoded_cursor + len(segment)] != segment:
                    return False
                after_segment = decoded_cursor + len(segment)
                if decoded[after_segment:after_segment + len(result)] == result \
                        and match_from(expression_index + 1, end, after_segment + len(result)):
                    return True
                if decoded.startswith(constants.DISPLAY_PENDING, after_segment):
                    for form in pending_forms(result):
                        if decoded.startswith(form, after_segment) \
                                and match_from(expression_index + 1, end, after_segment + len(form)):
                            return True
                return match_from(expression_index + 1, end, after_segment)
            except Exception as inner_error:
                raise RuntimeError(f"match_from failed: {inner_error}") from inner_error

        return match_from(0, 0, 0)
    except Exception as error:
        raise RuntimeError(f"matches_some_results failed: {error}") from error


def classify(decoded, text, oracle):
    """Return OUTCOME_CORRECT, OUTCOME_NO_RESULT, OUTCOME_PARTIAL, OUTCOME_PENDING or OUTCOME_WRONG
    for one line as a reader sees it (see the module docstring).

    Args:
        decoded: visible text (results unmarked, hidden glyphs already removed).
        text: the input line.
        oracle: testlib.Oracle.
    """
    try:
        if decoded == oracle.render(text):
            return OUTCOME_CORRECT
        if decoded == text:
            return OUTCOME_NO_RESULT
        if matches_some_results(decoded, text, oracle.expressions(text)):
            # Every match of a line that shows a block uses a pending form, and no other match does.
            return OUTCOME_PENDING if constants.DISPLAY_PENDING in decoded else OUTCOME_PARTIAL
        return OUTCOME_WRONG
    except Exception as error:
        raise RuntimeError(f"classify failed: {error}") from error


def remainder_form_oracle(oracle):
    """Return the ss02 (remainder form, D55) Oracle of a font's Oracle: the same widths and boundary.

    Args:
        oracle: testlib.Oracle of the font (decimal division form).
    """
    try:
        widths = testlib.OperandWidths(oracle.max_digits, oracle.addsub_digits, oracle.fraction_digits,
                                       oracle.chain_operands, div_digits=oracle.div_digits)
        return testlib.Oracle(widths, oracle.boundary_mode, oracle.decomposes, oracle.skips_ignorables,
                              division_form=constants.DIVISION_FORM_REMAINDER)
    except Exception as error:
        raise RuntimeError(f"remainder_form_oracle failed: {error}") from error


class FeatureShaper:
    """A HarfBuzzShaper that also switches on fixed features in every shaping (the ss02 sweep, D55)."""

    def __init__(self, shaper, extra_features):
        """Wrap a shaper.

        Args:
            shaper: testlib.HarfBuzzShaper.
            extra_features: dict of feature tag -> bool added to every shaping.
        """
        try:
            self.shaper = shaper
            self.extra_features = dict(extra_features)
            self.uharfbuzz = shaper.uharfbuzz
        except Exception as error:
            raise RuntimeError(f"FeatureShaper init failed: {error}") from error

    def shape_full(self, text, features=None, font=None):
        """Shape like HarfBuzzShaper.shape_full, with the extra features on.

        Args:
            text: input line.
            features: feature settings of the caller (burner groups).
            font: optional uharfbuzz.Font.
        """
        try:
            merged = dict(features or {})
            merged.update(self.extra_features)
            return self.shaper.shape_full(text, merged, font)
        except Exception as error:
            raise RuntimeError(f"FeatureShaper.shape_full failed: {error}") from error


def remainder_form_checkers(shaper, oracle, control):
    """Return {variant label: (shaper, oracle)}: "" is the font as is, REMAINDER_FORM_LABEL has ss02 on (D55).

    Args:
        shaper: testlib.HarfBuzzShaper of the font.
        oracle: testlib.Oracle of the font.
        control: True for the v1 control (no ss02 variant).
    """
    try:
        checkers = {"": (shaper, oracle)}
        if not control:
            checkers[REMAINDER_FORM_LABEL] = (FeatureShaper(shaper, REMAINDER_FORM_FEATURES),
                                              remainder_form_oracle(oracle))
        return checkers
    except Exception as error:
        raise RuntimeError(f"remainder_form_checkers failed: {error}") from error


def run_burners(shaper, burner_font, display_map, oracle, text, burner_count, hidden_advances=False, fine_count=0):
    """Shape ``text`` with ``burner_count`` burners; return (succeeded, outcome, decoded).

    Args:
        shaper: HarfBuzzShaper.
        burner_font: uharfbuzz.Font of the instrumented copy.
        display_map: display map of the font.
        oracle: testlib.Oracle.
        text: input line.
        burner_count: number of burner passes switched on.
        hidden_advances: True for the v1 control, whose hidden glyphs are blank 600-unit cells.
        fine_count: number of fine burner passes switched on.

    Returns (succeeded, outcome, decoded, qmark): qmark is None for a font without `=?` glyphs, else
    {"shown": the visible text with `=?` marked, "states": qmark_states, or None when the line is WRONG}.
    """
    try:
        names, clusters, succeeded = shaper.shape_full(text, burner_features(burner_count, fine_count), font=burner_font)
        decoded = visible_text(testlib.decode_glyphs(names, clusters, text, display_map), hidden_advances)
        outcome = classify(decoded, text, oracle)
        qmark = None
        if testlib.has_qmark(display_map):
            shown = visible_text(testlib.decode_glyphs(names, clusters, text, display_map, mark_qmark=True),
                                 hidden_advances)
            states = None if outcome == OUTCOME_WRONG else qmark_states(shown, text, oracle)
            qmark = {"shown": shown, "states": states}
        return succeeded, outcome, decoded, qmark
    except Exception as error:
        raise RuntimeError(f"run_burners({text!r}, {burner_count}) failed: {error}") from error


def first_abort_count(shaper, burner_font, text, lower):
    """Return the smallest burner count >= ``lower`` at which shaping aborts (None if none up to the limit).

    Abort thresholds are monotone in the burner count, so a galloping search from ``lower`` is used.

    Args:
        shaper: HarfBuzzShaper.
        burner_font: uharfbuzz.Font of the instrumented copy.
        text: input line.
        lower: a burner count known not to be above the answer.
    """
    try:
        def aborts(burner_count):
            """Return True if shaping with this many burners hits the budget."""
            try:
                return not shaper.shape_full(text, burner_features(burner_count), font=burner_font)[2]
            except Exception as inner_error:
                raise RuntimeError(f"aborts({burner_count}) failed: {inner_error}") from inner_error

        if not aborts(BURNER_LIMIT):
            return None
        if aborts(lower):
            return lower
        low, step, high = lower, 1, None
        while high is None:
            probe = min(BURNER_LIMIT, low + step)
            if aborts(probe):
                high = probe
            else:
                low, step = probe, step * 2
        while high - low > 1:
            middle = (low + high) // 2
            if aborts(middle):
                high = middle
            else:
                low = middle
        return high
    except Exception as error:
        raise RuntimeError(f"first_abort_count({text!r}) failed: {error}") from error


def lookup_thresholds(shaper, truncated_fonts, text):
    """Return [A_0 .. A_n]: A_k is the smallest burner count that aborts when only the first k lookups
    of rlig run. A_0 is where the burners alone exhaust the budget; A_n is the font's own first abort.

    Args:
        shaper: HarfBuzzShaper.
        truncated_fonts: [uharfbuzz.Font] for k = 0 .. n lookups.
        text: input line.
    """
    try:
        count = len(truncated_fonts) - 1
        thresholds = [None] * (count + 1)
        lower = 0
        for lookup_count in range(count, -1, -1):
            found = first_abort_count(shaper, truncated_fonts[lookup_count], text, lower)
            if found is None:
                raise RuntimeError(f"{text.strip()[:30]!r}: no abort with {lookup_count} lookups and {BURNER_LIMIT} burners")
            thresholds[lookup_count] = lower = found
        return thresholds
    except Exception as error:
        raise RuntimeError(f"lookup_thresholds({text!r}) failed: {error}") from error


def expected_hit_lookups(text, shows_result, mul_grid=None):
    """Return the lookups every abort sweep of a long line must hit at least once (those that charge ops
    for this line): the front end always, ZEROS and SEAL when a result is shown, and the heavy
    lookups of each operator that occurs in the line.

    Args:
        text: input line.
        shows_result: True if the oracle shows a result on this line.
        mul_grid: the x engine of the font (testlib.load_display_map's widths.mul_grid; None: the sweep
            worker's font, else constants.DEFAULT_MUL_GRID).
    """
    try:
        if mul_grid is None:
            mul_grid = _SWEEP_WORKER.get("mul_grid", constants.DEFAULT_MUL_GRID)
        register = mul_grid == constants.MUL_GRID_REGISTER
        expected = list(ALWAYS_HIT_LOOKUPS)
        if shows_result:
            expected += list(RESULT_HIT_LOOKUPS)
        for operator_chars, lookups in OPERATOR_HIT_LOOKUPS:
            if register and operator_chars == testlib.MUL_OPERATORS:
                lookups = REGISTER_HIT_LOOKUPS
            if any(character in text for character in operator_chars):
                expected += [name for name in lookups if name not in expected]
        if MULTI_DIGIT_MULTIPLIER.search(text):
            multi = REGISTER_MULTI_DIGIT_HIT_LOOKUPS if register else (constants.LOOKUP_MUL_FILL_A,
                                                                        constants.LOOKUP_MUL_CSA)
            expected += [name for name in multi if name not in expected]
        return expected
    except Exception as error:
        raise RuntimeError(f"expected_hit_lookups failed: {error}") from error


def first_abort_fine(shaper, burner_font, text, burner_count):
    """Return the smallest fine burner count that makes shaping abort at ``burner_count`` coarse burners
    (None if even FINE_LIMIT fine passes do not).

    Args:
        shaper: HarfBuzzShaper.
        burner_font: uharfbuzz.Font of the instrumented copy.
        text: input line (with the trailing fine glyph).
        burner_count: coarse burner passes switched on.
    """
    try:
        def aborts(fine_count):
            """Return True if shaping with this many fine passes hits the budget."""
            try:
                return not shaper.shape_full(text, burner_features(burner_count, fine_count), font=burner_font)[2]
            except Exception as inner_error:
                raise RuntimeError(f"aborts({fine_count}) failed: {inner_error}") from inner_error

        if not aborts(FINE_LIMIT):
            return None
        low, high = -1, FINE_LIMIT
        while high - low > 1:
            middle = (low + high) // 2
            if aborts(middle):
                high = middle
            else:
                low = middle
        return high
    except Exception as error:
        raise RuntimeError(f"first_abort_fine({text!r}, {burner_count}) failed: {error}") from error


def evenly_spaced(first, stop, limit):
    """Return at most ``limit`` evenly spaced integers of range(first, stop), both ends included.

    Args:
        first: first integer.
        stop: one past the last integer.
        limit: maximum number of integers returned.
    """
    try:
        count = stop - first
        if count <= limit:
            return list(range(first, stop))
        return sorted({first + round(index * (count - 1) / (limit - 1)) for index in range(limit)})
    except Exception as error:
        raise RuntimeError(f"evenly_spaced({first}, {stop}) failed: {error}") from error


def plan_runs(shaper, truncated_fonts, lookup_names, text, fine_lookups=()):
    """Return ([(label, coarse burners, fine burners)], {lookup: number of coarse burner steps}, [zero-cost lookups]).

    A lookup is zero-cost for the line when the fine search shows that running it moves no abort point
    (it charges fewer ops than the 2-op resolution of one fine burner), so no abort can land inside it.

    Per lookup k: up to SAMPLES_PER_LOOKUP coarse burner counts whose abort first happens in k; for the
    lookups in ``fine_lookups`` that have at most FINE_IF_STEPS_AT_MOST coarse steps, also two fine-burner
    runs placed inside k (so lookups cheaper than one coarse step are still hit); then the burner-only region.

    Args:
        shaper: HarfBuzzShaper.
        truncated_fonts: [uharfbuzz.Font] for k = 0 .. n lookups.
        lookup_names: names of the n lookups of rlig in order.
        text: input line (with the trailing fine glyph).
        fine_lookups: names of the lookups worth a fine search (those expected to charge ops).
    """
    try:
        thresholds = lookup_thresholds(shaper, truncated_fonts, text)
        if thresholds[0] + BURNER_MARGIN > BURNER_LIMIT:
            raise RuntimeError(f"{text.strip()[:30]!r}: burner-only region not reached below {BURNER_LIMIT}")
        plan, steps, zero_cost = [], {}, []
        for lookup_count in range(1, len(thresholds)):
            name = lookup_names[lookup_count - 1]
            low, high = thresholds[lookup_count], thresholds[lookup_count - 1]
            steps[name] = high - low
            plan += [(name, burner_count, 0) for burner_count in evenly_spaced(low, high, SAMPLES_PER_LOOKUP)]
            if low >= 1 and name in fine_lookups and high - low <= FINE_IF_STEPS_AT_MOST:
                with_lookup = first_abort_fine(shaper, truncated_fonts[lookup_count], text, low - 1)
                without_lookup = first_abort_fine(shaper, truncated_fonts[lookup_count - 1], text, low - 1)
                without_lookup = FINE_LIMIT + 1 if without_lookup is None else without_lookup
                if with_lookup is not None and without_lookup == with_lookup and high == low:
                    zero_cost.append(name)
                if with_lookup is not None and without_lookup > with_lookup:
                    plan += [(name, low - 1, fine) for fine in sorted({with_lookup, (with_lookup + without_lookup - 1) // 2})]
        steps[LOOKUP_BURNERS] = BURNER_MARGIN + 1
        plan += [(LOOKUP_BURNERS, burner_count, 0)
                 for burner_count in range(thresholds[0], thresholds[0] + BURNER_MARGIN + 1)]
        return plan, steps, zero_cost
    except Exception as error:
        raise RuntimeError(f"plan_runs({text!r}) failed: {error}") from error


def sweep_line(shaper, burner_font, display_map, oracle, text, sweep_count, hidden_advances=False,
               truncated_fonts=None, lookup_names=None):
    """Sweep the abort point through the pipeline for one line; return a summary dict.

    Without ``truncated_fonts`` (the v1 control) the old sweep runs: from the first abort upward for
    ``sweep_count`` burner counts. With them (D46) the line gets a trailing fine-burner glyph and every
    lookup of the pipeline is sampled (see plan_runs), with the lookup running at each abort recorded.

    Args:
        shaper: HarfBuzzShaper (for glyph names).
        burner_font: uharfbuzz.Font of the instrumented copy.
        display_map: display map of the font.
        oracle: testlib.Oracle.
        text: input line.
        sweep_count: control sweep length (burner counts above the first abort).
        hidden_advances: True for the v1 control, whose hidden glyphs are blank 600-unit cells.
        truncated_fonts: burner fonts keeping the first k lookups, k = 0..n (None for the control).
        lookup_names: names of the n lookups of rlig in order.
    """
    try:
        counts = {outcome: 0 for outcome in OUTCOMES}
        wrong_examples = []
        hits, fine_hits = {}, {}
        swept = text if truncated_fonts is None else text + FINE_CHAR
        has_qmark = testlib.has_qmark(display_map)
        qmark_totals = dict.fromkeys(QMARK_STATES, 0)
        qmark_gaps_by_lookup, qmark_examples, qmark_by_lookup = {}, [], {}

        def run(burner_count, fine_count=0):
            """Shape the line with this many burners."""
            try:
                return run_burners(shaper, burner_font, display_map, oracle, swept, burner_count, hidden_advances, fine_count)
            except Exception as inner_error:
                raise RuntimeError(f"run({burner_count}, {fine_count}) failed: {inner_error}") from inner_error

        clean_run = run(0)
        if not clean_run[0]:
            raise RuntimeError(f"{swept!r} aborts even without burners")
        clean_outcome = clean_run[1]
        clean_qmark_ok = (not has_qmark) or clean_run[3]["shown"] == oracle.render(swept, mark_qmark=True)
        steps, zero_cost = {}, []
        if truncated_fonts is None:
            if run(BURNER_LIMIT)[0]:
                raise RuntimeError(f"{swept!r}: {BURNER_LIMIT} burner passes do not exhaust the budget")
            first = first_abort_count(shaper, burner_font, swept, 0)
            plan = [(None, burner_count, 0) for burner_count in range(first, min(BURNER_LIMIT, first + sweep_count) + 1)]
        else:
            shows_result = oracle.render(swept) != swept
            expected = expected_hit_lookups(text, shows_result) if len(text.strip()) >= LONG_LINE_LENGTH else []
            plan, steps, zero_cost = plan_runs(shaper, truncated_fonts, lookup_names, swept, expected)
            first = min(burner_count for _label, burner_count, _fine in plan)
        aborted_runs = 0
        for label, burner_count, fine_count in plan:
            succeeded, outcome, decoded, qmark = run(burner_count, fine_count)
            if succeeded:
                continue
            aborted_runs += 1
            counts[outcome] += 1
            if qmark is not None and qmark["states"] is not None:
                add_states_by_lookup(qmark_by_lookup, label or LOOKUP_BURNERS, qmark["states"])
                for state, count in qmark["states"].items():
                    qmark_totals[state] += count
                gaps = sum(qmark["states"][state] for state in QMARK_GAPS)
                if gaps:
                    gap_label = label or LOOKUP_BURNERS
                    qmark_gaps_by_lookup[gap_label] = qmark_gaps_by_lookup.get(gap_label, 0) + gaps
                if any(qmark["states"][state] for state in QMARK_FAILURES) and len(qmark_examples) < 5:
                    qmark_examples.append({"burners": burner_count, "fine": fine_count, "lookup": label,
                                           "shown": qmark["shown"], "states": qmark["states"]})
            if label is not None:
                hits[label] = hits.get(label, 0) + 1
                fine_hits[label] = fine_hits.get(label, 0) + (1 if fine_count else 0)
            if outcome in (OUTCOME_WRONG, OUTCOME_PENDING) and len(wrong_examples) < 5:
                wrong_examples.append({"burners": burner_count, "fine": fine_count, "shown": decoded,
                                       "outcome": outcome})
        summary = {"input": text, "clean_outcome": clean_outcome, "aborted_runs": aborted_runs,
                   "outcomes_after_abort": counts, "wrong_examples": wrong_examples,
                   "largest_abort_free_burners": first - 1}
        if has_qmark:
            summary.update({"qmark_clean_ok": clean_qmark_ok, "qmark_states": qmark_totals,
                            "qmark_gaps_by_lookup": qmark_gaps_by_lookup, "qmark_states_by_lookup": qmark_by_lookup,
                            "qmark_failure_examples": qmark_examples})
        if truncated_fonts is not None:
            summary.update({"lookup_hits": hits, "fine_hits": fine_hits, "coarse_steps_per_lookup": steps,
                            "expected_hits": expected, "zero_cost_lookups": zero_cost,
                            "missing_hits": [name for name in expected if not hits.get(name) and name not in zero_cost]})
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_line({text!r}) failed: {error}") from error


def engine_finishes_type8(version_string):
    """Return True if this HarfBuzz version finishes every Type 8 pass after an abort (< 15.2, D50).

    Args:
        version_string: e.g. "15.0.0".
    """
    try:
        version = tuple(int(part) for part in version_string.split(".")[:3])
        return version < constants.HARFBUZZ_ABORT_STOPS_TYPE8
    except Exception as error:
        raise RuntimeError(f"engine_finishes_type8({version_string!r}) failed: {error}") from error


def rlig_lookup_names(top_level):
    """Return the top-level lookups the burner fonts keep in rlig, in order (display lookups dropped).

    Args:
        top_level: the build's top-level lookup names (testlib.top_level_lookups).
    """
    try:
        return [name for name in top_level if name not in constants.DISPLAY_LOOKUPS + constants.KDIV_DISPLAY_LOOKUPS]
    except Exception as error:
        raise RuntimeError(f"rlig_lookup_names failed: {error}") from error


def build_truncated_fonts(shaper, font_path, top_level=constants.TOP_LEVEL_LOOKUPS):
    """Return ([uharfbuzz.Font for k = 0..n lookups of rlig], [lookup names]) for attributing aborts.

    Args:
        shaper: HarfBuzzShaper.
        font_path: path of the TTF.
        top_level: the build's top-level lookup names (testlib.build_options; main's by default).
    """
    try:
        names = rlig_lookup_names(top_level)
        fonts = [shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(build_burner_font(font_path, lookup_limit)))
                 for lookup_limit in range(len(names) + 1)]
        return fonts, names
    except Exception as error:
        raise RuntimeError(f"build_truncated_fonts({font_path}) failed: {error}") from error


def _build_burner_bytes(task):
    """Return build_burner_font(font path, lookup limit) in a worker (sharded setup).

    Args:
        task: (font path, lookup limit or None).
    """
    try:
        font_path, lookup_limit = task
        return build_burner_font(font_path, lookup_limit)
    except Exception as error:
        raise RuntimeError(f"_build_burner_bytes failed: {error}") from error


# Per-worker state of the sharded sweep (filled by _init_sweep_worker in each spawned worker).
_SWEEP_WORKER = {}


def _init_sweep_worker(font_path, display_path, boundary_mode, sweep_count, control, burner_bytes, truncated_bytes,
                       lookup_names):
    """Open this worker's own shaper, oracle, burner font and truncated burner fonts (testpool initializer).

    Args:
        font_path: TTF path.
        display_path: display-map path.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        sweep_count: --sweep.
        control: True for the v1 control.
        burner_bytes: bytes of build_burner_font(font_path).
        truncated_bytes: bytes of build_burner_font(font_path, k) for k = 0..n, or None (control).
        lookup_names: names of the n lookups of rlig in order, or None (control).
    """
    try:
        max_digits, display_map = testlib.load_display_map(display_path)
        shaper = testlib.HarfBuzzShaper(font_path)
        uharfbuzz = shaper.uharfbuzz
        oracle = testlib.build_oracle_pattern(max_digits, boundary_mode)
        _SWEEP_WORKER.update({
            "mul_grid": getattr(max_digits, "mul_grid", constants.DEFAULT_MUL_GRID),
            "variant_checkers": remainder_form_checkers(shaper, oracle, control), "display_map": display_map,
            "burner_font": uharfbuzz.Font(uharfbuzz.Face(burner_bytes)),
            "truncated_fonts": None if truncated_bytes is None else [
                uharfbuzz.Font(uharfbuzz.Face(font_bytes)) for font_bytes in truncated_bytes],
            "lookup_names": lookup_names, "sweep_count": sweep_count, "control": control})
    except Exception as error:
        raise RuntimeError(f"_init_sweep_worker failed: {error}") from error


def _sweep_one_line(task):
    """Run sweep_line on one (line, variant) in a worker; return its summary dict.

    Args:
        task: (input line, variant label: "" or REMAINDER_FORM_LABEL).
    """
    try:
        text, variant = task
        line_shaper, line_oracle = _SWEEP_WORKER["variant_checkers"][variant]
        return sweep_line(line_shaper, _SWEEP_WORKER["burner_font"], _SWEEP_WORKER["display_map"],
                          line_oracle, text, _SWEEP_WORKER["sweep_count"],
                          hidden_advances=_SWEEP_WORKER["control"], truncated_fonts=_SWEEP_WORKER["truncated_fonts"],
                          lookup_names=_SWEEP_WORKER["lookup_names"])
    except Exception as error:
        raise RuntimeError(f"_sweep_one_line failed: {error}") from error


def sweep_lines_sharded(font_path, display_path, boundary_mode, arguments, lines, jobs,
                        top_level=constants.TOP_LEVEL_LOOKUPS):
    """Return [sweep_line summary] for every (line, variant), in order, computed by ``jobs`` workers.

    The burner fonts (the full one and, unless --control, the copies truncated to k = 0..n lookups, the
    slow part of the setup) are compiled in parallel once and handed to every worker as bytes; then one
    task per line (longest lines first, results back in line order). Each summary is exactly the one
    sweep_line returns in-process.

    Args:
        font_path: TTF path.
        display_path: display-map path.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        arguments: parsed arguments (sweep, control).
        lines: (input line, variant label) pairs, as main sweeps them.
        jobs: worker count.
        top_level: the build's top-level lookup names (testlib.build_options; main's by default).
    """
    try:
        # Same lookup list as build_truncated_fonts.
        lookup_names = None if arguments.control else rlig_lookup_names(top_level)
        limits = [None] + ([] if arguments.control else list(range(len(lookup_names) + 1)))
        font_bytes = testpool.map_ordered(_build_burner_bytes, [(font_path, limit) for limit in limits], jobs)
        truncated_bytes = None if arguments.control else font_bytes[1:]
        return testpool.map_ordered(_sweep_one_line, list(lines), jobs, _init_sweep_worker,
                                    (font_path, display_path, boundary_mode, arguments.sweep, arguments.control,
                                     font_bytes[0], truncated_bytes, lookup_names),
                                    cost=lambda task: len(task[0].strip()))
    except Exception as error:
        raise RuntimeError(f"sweep_lines_sharded failed: {error}") from error


def main(argv=None):
    """Run the forced-abort sweep and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        if arguments.control:
            font_path, display_path, boundary_mode, label = (CONTROL_FONT, CONTROL_DISPLAY,
                                                             constants.BOUNDARY_LOOSE, "v1-control")
        elif arguments.font:
            font_path, display_path = arguments.font, arguments.display
            boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
            label = os.path.splitext(os.path.basename(arguments.font))[0]
        else:
            paths = constants.font_paths(arguments.style)
            font_path = arguments.font or paths["ttf"]
            display_path = arguments.display or paths["display_map"]
            boundary_mode, label = test_harfbuzz.STYLE_BOUNDARY[arguments.style], arguments.style
        top_level, tier1_digits = (constants.CHAIN_TOP_LEVEL_LOOKUPS, None) if arguments.control \
            else testlib.build_options(display_path)
        report_path = arguments.report or os.path.join(constants.REPORTS_DIR, f"abort-safety-{label}.json")
        max_digits, display_map = testlib.load_display_map(display_path)
        oracle = testlib.build_oracle_pattern(max_digits, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        prefix = "" if arguments.control else test_harfbuzz.sentinel_prefix(boundary_mode)
        has_qmark = testlib.has_qmark(display_map)
        addsub_digits = None if arguments.control else constants.DEFAULT_ADDSUB_DIGITS
        jobs = testpool.resolve_jobs(arguments.jobs)
        corpus_lines = test_lines(max_digits, prefix, addsub_digits, tier1_digits)
        if has_qmark:
            corpus_lines += qmark_lines(max_digits, prefix, addsub_digits)
        sweeps = [(text, "") for text in corpus_lines]
        if not arguments.control:
            # D55: every division line again with ss02 on (the remainder form, display only).
            sweeps += [(text, REMAINDER_FORM_LABEL) for text, _label in list(sweeps)
                       if test_harfbuzz.is_division_line(text)]
        summaries = sweep_lines_sharded(font_path, display_path, boundary_mode, arguments, sweeps, jobs, top_level) \
            if jobs > 1 else None
        variant_checkers = None if summaries else remainder_form_checkers(shaper, oracle, arguments.control)
        burner_font = None if summaries else shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(build_burner_font(font_path)))
        truncated_fonts, lookup_names = (None, None) if arguments.control or summaries \
            else build_truncated_fonts(shaper, font_path, top_level)
        hits_total = {}
        missing_hits = []
        results = []
        totals = {outcome: 0 for outcome in OUTCOMES}
        clean_failures = 0
        qmark_totals = dict.fromkeys(QMARK_STATES, 0)
        qmark_gaps_total, qmark_clean_failures, qmark_by_lookup_total = {}, [], {}
        for line_index, (text, variant) in enumerate(sweeps):
            if summaries:
                summary = summaries[line_index]
            else:
                line_shaper, line_oracle = variant_checkers[variant]
                summary = sweep_line(line_shaper, burner_font, display_map, line_oracle, text, arguments.sweep,
                                     hidden_advances=arguments.control, truncated_fonts=truncated_fonts,
                                     lookup_names=lookup_names)
            summary["variant"] = variant.strip()
            results.append(summary)
            for name, count in summary.get("lookup_hits", {}).items():
                hits_total[name] = hits_total.get(name, 0) + count
            if summary.get("missing_hits"):
                missing_hits.append({"input": text.strip()[:60], "missing": summary["missing_hits"]})
            for outcome, count in summary["outcomes_after_abort"].items():
                totals[outcome] += count
            if summary["clean_outcome"] != OUTCOME_CORRECT:
                clean_failures += 1
            if has_qmark:
                for state, count in summary["qmark_states"].items():
                    qmark_totals[state] += count
                for name, count in summary["qmark_gaps_by_lookup"].items():
                    qmark_gaps_total[name] = qmark_gaps_total.get(name, 0) + count
                for name, states in summary["qmark_states_by_lookup"].items():
                    add_states_by_lookup(qmark_by_lookup_total, name, states)
                if not summary["qmark_clean_ok"]:
                    qmark_clean_failures.append(text.strip()[:60] + variant)
                for example in summary["qmark_failure_examples"][:2]:
                    print(f"      QMARK FAILURE with {example['burners']} burners in {example['lookup']}: "
                          f"{example['shown']!r} {example['states']}")
            print(f"[abort {label}{variant}] {text.strip()[:44]:44s} aborted {summary['aborted_runs']:4d}: "
                  f"correct {summary['outcomes_after_abort'][OUTCOME_CORRECT]:4d} "
                  f"no-result {summary['outcomes_after_abort'][OUTCOME_NO_RESULT]:4d} "
                  f"partial {summary['outcomes_after_abort'][OUTCOME_PARTIAL]:4d} "
                  f"pending {summary['outcomes_after_abort'][OUTCOME_PENDING]:4d} "
                  f"WRONG {summary['outcomes_after_abort'][OUTCOME_WRONG]:4d}")
            for example in summary["wrong_examples"][:2]:
                print(f"      {example.get('outcome', OUTCOME_WRONG)} with {example['burners']} burners: "
                      f"{example['shown']!r}")
        if totals[OUTCOME_WRONG]:
            verdict = "unsafe"
        elif totals[OUTCOME_NO_RESULT] or totals[OUTCOME_PARTIAL] or totals[OUTCOME_PENDING]:
            verdict = "fail-closed"
        else:
            verdict = "abort-exact"
        report = {"font": font_path, "label": label, "harfbuzz": shaper.uharfbuzz.version_string(),
                  "burner_groups": BURNER_GROUP_COUNT, "sweep_per_line": arguments.sweep,
                  "aborted_runs_total": sum(totals.values()), "outcomes_after_abort": totals,
                  "lines_wrong_without_abort": clean_failures, "verdict": verdict,
                  "lookup_hits_total": hits_total,
                  "long_lines_missing_expected_hits": missing_hits, "lines": results}
        if has_qmark:
            report.update({"qmark_states": qmark_totals, "qmark_gaps_by_lookup": qmark_gaps_total,
                           "qmark_states_by_lookup": qmark_by_lookup_total,
                           "qmark_clean_failures": qmark_clean_failures})
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"ABORT SAFETY {label}: {sum(totals.values())} aborted shapings -> correct {totals[OUTCOME_CORRECT]}, "
              f"no result {totals[OUTCOME_NO_RESULT]}, partial {totals[OUTCOME_PARTIAL]}, "
              f"pending {totals[OUTCOME_PENDING]}, WRONG {totals[OUTCOME_WRONG]} => {verdict.upper()} "
              f"-> {report_path}")
        # D50: before HarfBuzz 15.2 every Type 8 pass finishes, so REVEAL uncovers or re-hides every block.
        blocks_must_vanish = engine_finishes_type8(shaper.uharfbuzz.version_string())
        if blocks_must_vanish and totals[OUTCOME_PENDING]:
            print(f"  PENDING BLOCKS LEFT on HarfBuzz {shaper.uharfbuzz.version_string()} (< 15.2): "
                  "REVEAL must uncover or re-hide every sealed glyph there")
        if not arguments.control:
            print(f"per-lookup abort hits (all lines, all pads): {hits_total}")
            for entry in missing_hits:
                print(f"  MISSING HITS {entry['input']!r}: {entry['missing']}")
        if arguments.control:
            return 0 if verdict == "unsafe" else 1
        pending_left = blocks_must_vanish and totals[OUTCOME_PENDING]
        qmark_failed = False
        if has_qmark:
            qmark_failed = bool(qmark_clean_failures) or any(qmark_totals[state] for state in QMARK_FAILURES)
            print(f"QMARK {label}: '=' states over all aborted shapings {qmark_totals}; gaps by lookup "
                  f"{qmark_gaps_total}; clean mismatches {len(qmark_clean_failures)} => "
                  f"{'FAIL' if qmark_failed else 'PASS'}")
        return 0 if (verdict != "unsafe" and clean_failures == 0 and not missing_hits and not pending_left
                     and not qmark_failed) else 1
    except Exception as error:
        raise RuntimeError(f"test_abort_safety main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
