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

Method: a test copy of the font gets BURNER passes in front of the whole pipeline. Each burner
pass is a chain lookup that matches every glyph and calls an identity lookup, so it costs a fixed
number of ops per glyph and changes nothing. The burners are split into 13 groups of 1, 2, 4, ...,
4096 aliased passes, each group under its own feature cv01..cv13 (not ss01: that is the bead display, D39), so ONE compiled font can burn any
number B = 0..8191 of passes just by switching features on. For every test line we find the
largest B without an abort (binary search), then sweep B upward: each step moves the abort point
a few ops earlier through the pipeline, from REVEAL back to the burners themselves. Every output
is classified as CORRECT (the oracle's rendering), NO RESULT (exactly the typed text), PARTIAL
(every expression shows either its exact result or no result, at least one of each) or WRONG
(any other output, i.e. some expression shows digits that are not its result). Classification is
per expression (v2, decision D37): an abort inside SEAL, which since D36 walks every result rod,
seals the expressions left of the abort point and none to its right, so a line of several
expressions can legitimately end up PARTIAL; fail-closed means no expression is ever WRONG.

--control runs the same sweep on the v1 build from before this rework (results revealed by the
Type 8 RIPPLE pass and finished by forward passes), which is expected to be UNSAFE: it shows the
test can detect the failure it looks for.
"""

import argparse
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fontTools.ttLib import TTFont  # noqa: E402
from fontTools.ttLib.tables import otTables  # noqa: E402

import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

BURNER_GROUP_COUNT = 13
BURNER_FEATURE_PREFIX = "cv"
EXTENSION_TYPE = constants.EXTENSION_LOOKUP_TYPE
CHAIN_CONTEXT_TYPE = 6
CONTEXT_TYPE = 5
DEFAULT_SWEEP = 600
MINIMUM_LINE_LENGTH = 8
OUTCOME_CORRECT = "correct"
OUTCOME_NO_RESULT = "no_result"
OUTCOME_PARTIAL = "partial"
OUTCOME_WRONG = "WRONG"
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
                            help="burner counts tested above the largest abort-free count")
        parser.add_argument("--control", action="store_true", help="run on the pre-rework v1 font instead")
        parser.add_argument("--report", default=None)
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


def make_burner_lookup(glyph_order, identity_index):
    """Return a chain lookup that matches any glyph and calls the identity lookup (a no-op that costs ops).

    Args:
        glyph_order: list of all glyph names.
        identity_index: LookupList index of the identity lookup.
    """
    try:
        coverage = otTables.Coverage()
        coverage.glyphs = list(glyph_order)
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


def build_burner_font(font_path):
    """Return the bytes of a copy of the font with 13 feature-switchable burner groups in front.

    Args:
        font_path: path of the TTF to instrument.
    """
    try:
        font = TTFont(font_path)
        glyph_order = font.getGlyphOrder()
        gsub = font["GSUB"].table
        old_lookups = list(gsub.LookupList.Lookup)
        burner_total = 2 ** BURNER_GROUP_COUNT - 1
        shift = 1 + burner_total
        for lookup in old_lookups:
            for lookup_type, subtable in inner_subtables(lookup):
                for record in substitution_records(lookup_type, subtable):
                    record.LookupListIndex += shift
        for feature_record in gsub.FeatureList.FeatureRecord:
            feature_record.Feature.LookupListIndex = [index + shift for index in feature_record.Feature.LookupListIndex]
            feature_record.Feature.LookupCount = len(feature_record.Feature.LookupListIndex)
        burner = make_burner_lookup(glyph_order, 0)
        gsub.LookupList.Lookup = [make_identity_lookup(glyph_order)] + [burner] * burner_total + old_lookups
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        next_burner_index = 1
        new_feature_indices = []
        for group_index in range(BURNER_GROUP_COUNT):
            group_size = 2 ** group_index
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
        raise RuntimeError(f"build_burner_font({font_path}) failed: {error}") from error


def burner_features(burner_count):
    """Return the feature dict that switches on exactly ``burner_count`` burner passes.

    Args:
        burner_count: 0 .. 2**BURNER_GROUP_COUNT - 1.
    """
    try:
        return {f"{BURNER_FEATURE_PREFIX}{group_index + 1:02d}": bool(burner_count >> group_index & 1)
                for group_index in range(BURNER_GROUP_COUNT)}
    except Exception as error:
        raise RuntimeError(f"burner_features failed: {error}") from error


def test_lines(max_digits, prefix):
    """Return representative lines: every operator, maximum lengths, negatives, several per line.

    Short lines are padded with trailing spaces so the burner groups can exhaust the budget.

    Args:
        max_digits: N.
        prefix: strict sentinel or nothing.
    """
    try:
        longest = "9" * max_digits
        power = "1" + "0" * (max_digits - 1)
        bodies = [
            "129+871=", "3-5=", "1\u22122=", "12\u00d79=", "17/5=", "7\u00f70=", "1+1=",
            f"{longest}+{longest}=", f"{longest}+1=", f"1-{longest}=", f"{power}-1=", f"{longest}-{power}=",
            f"{longest}*9=", f"{longest}\u00d77=", f"{longest}/7=", f"{power}\u00f79=",
            "12345678901234567890-98765432109876543210=", "98765432109876543210/3=",
            # v2 syntax (D44): decimals, a negative first operand, chains of up to M = 4 operands.
            "1.5+2.25=", "-3+5=", "0.5-0.5=", "-1.25-0.75=", "10\u22122\u22123=", "1-2+3-4=",
            f"-{longest}.99999999-{longest}.99999999+{longest}.5\u2212{power}.00000001=",
            f"{longest}.99999999+0.00000001=",
        ]
        lines = [prefix + body for body in bodies]
        lines.append(f"{prefix}129+871= {prefix}3-5= {prefix}12\u00d79= {prefix}17/5=")
        lines.append(f"{prefix}{longest}+{longest}= {prefix}{longest}*9= {prefix}1-{longest}=")
        lines.append(f"{prefix}1.5+2= {prefix}-3+5= {prefix}1-2+3-4= {prefix}0.1+0.2=")
        # The multiplication grid (D43): full N x N, the 2N-digit product, B too long, several grids.
        half = "7" * (max_digits // 2)
        lines += [f"{prefix}{longest}\u00d7{longest}=", f"{prefix}1\u00d7{longest}=", f"{prefix}512*512=",
                  f"{prefix}{half}\u00d7{half}9=", f"{prefix}1\u00d7{longest}9=",
                  f"{prefix}3\u00d77= {prefix}45\u00d767= {prefix}891\u00d7234= {prefix}5678*9012="]
        return [line.ljust(MINIMUM_LINE_LENGTH) for line in lines]
    except Exception as error:
        raise RuntimeError(f"test_lines failed: {error}") from error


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


def matches_some_results(decoded, text, expressions):
    """Return True if ``decoded`` is ``text`` with each expression's result either inserted
    exactly after its '=' or left out (per-expression fail-closed, decision D37).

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
                return match_from(expression_index + 1, end, after_segment)
            except Exception as inner_error:
                raise RuntimeError(f"match_from failed: {inner_error}") from inner_error

        return match_from(0, 0, 0)
    except Exception as error:
        raise RuntimeError(f"matches_some_results failed: {error}") from error


def classify(decoded, text, oracle):
    """Return OUTCOME_CORRECT, OUTCOME_NO_RESULT, OUTCOME_PARTIAL or OUTCOME_WRONG for one line
    as a reader sees it (see the module docstring).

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
            return OUTCOME_PARTIAL
        return OUTCOME_WRONG
    except Exception as error:
        raise RuntimeError(f"classify failed: {error}") from error


def sweep_line(shaper, burner_font, display_map, oracle, text, sweep_count, hidden_advances=False):
    """Sweep the abort point through the pipeline for one line; return a summary dict.

    Args:
        shaper: HarfBuzzShaper (for glyph names).
        burner_font: uharfbuzz.Font of the instrumented copy.
        display_map: display map of the font.
        oracle: testlib.Oracle.
        text: input line.
        sweep_count: number of burner counts to test above the largest abort-free count.
        hidden_advances: True for the v1 control, whose hidden glyphs are blank 600-unit cells.
    """
    try:
        burner_limit = 2 ** BURNER_GROUP_COUNT - 1

        def run(burner_count):
            """Shape with ``burner_count`` burners; return (succeeded, outcome, decoded)."""
            try:
                names, clusters, succeeded = shaper.shape_full(text, burner_features(burner_count), font=burner_font)
                decoded = visible_text(testlib.decode_glyphs(names, clusters, text, display_map), hidden_advances)
                return succeeded, classify(decoded, text, oracle), decoded
            except Exception as inner_error:
                raise RuntimeError(f"run({burner_count}) failed: {inner_error}") from inner_error

        low, high = 0, burner_limit
        if not run(low)[0]:
            raise RuntimeError(f"{text!r} aborts even without burners")
        if run(high)[0]:
            raise RuntimeError(f"{text!r}: {burner_limit} burner passes do not exhaust the budget")
        while high - low > 1:
            middle = (low + high) // 2
            if run(middle)[0]:
                low = middle
            else:
                high = middle
        counts = {OUTCOME_CORRECT: 0, OUTCOME_NO_RESULT: 0, OUTCOME_PARTIAL: 0, OUTCOME_WRONG: 0}
        wrong_examples = []
        aborted_runs = 0
        for burner_count in range(high, min(burner_limit, high + sweep_count) + 1):
            succeeded, outcome, decoded = run(burner_count)
            if succeeded:
                continue
            aborted_runs += 1
            counts[outcome] += 1
            if outcome == OUTCOME_WRONG and len(wrong_examples) < 5:
                wrong_examples.append({"burners": burner_count, "shown": decoded})
        clean_outcome = run(low)[1]
        return {"input": text, "largest_abort_free_burners": low, "clean_outcome": clean_outcome,
                "aborted_runs": aborted_runs, "outcomes_after_abort": counts, "wrong_examples": wrong_examples}
    except Exception as error:
        raise RuntimeError(f"sweep_line({text!r}) failed: {error}") from error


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
        else:
            paths = constants.font_paths(arguments.style)
            font_path, display_path = paths["ttf"], paths["display_map"]
            boundary_mode, label = test_harfbuzz.STYLE_BOUNDARY[arguments.style], arguments.style
        report_path = arguments.report or os.path.join(constants.REPORTS_DIR, f"abort-safety-{label}.json")
        max_digits, display_map = testlib.load_display_map(display_path)
        oracle = testlib.build_oracle_pattern(max_digits, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        burner_font = shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(build_burner_font(font_path)))
        prefix = "" if arguments.control else test_harfbuzz.sentinel_prefix(boundary_mode)
        results = []
        totals = {OUTCOME_CORRECT: 0, OUTCOME_NO_RESULT: 0, OUTCOME_PARTIAL: 0, OUTCOME_WRONG: 0}
        clean_failures = 0
        for text in test_lines(max_digits, prefix):
            summary = sweep_line(shaper, burner_font, display_map, oracle, text, arguments.sweep,
                                 hidden_advances=arguments.control)
            results.append(summary)
            for outcome, count in summary["outcomes_after_abort"].items():
                totals[outcome] += count
            if summary["clean_outcome"] != OUTCOME_CORRECT:
                clean_failures += 1
            print(f"[abort {label}] {text.strip()[:44]:44s} aborted {summary['aborted_runs']:4d}: "
                  f"correct {summary['outcomes_after_abort'][OUTCOME_CORRECT]:4d} "
                  f"no-result {summary['outcomes_after_abort'][OUTCOME_NO_RESULT]:4d} "
                  f"partial {summary['outcomes_after_abort'][OUTCOME_PARTIAL]:4d} "
                  f"WRONG {summary['outcomes_after_abort'][OUTCOME_WRONG]:4d}")
            for example in summary["wrong_examples"][:2]:
                print(f"      wrong with {example['burners']} burners: {example['shown']!r}")
        if totals[OUTCOME_WRONG]:
            verdict = "unsafe"
        elif totals[OUTCOME_NO_RESULT] or totals[OUTCOME_PARTIAL]:
            verdict = "fail-closed"
        else:
            verdict = "abort-exact"
        report = {"font": font_path, "label": label, "harfbuzz": shaper.uharfbuzz.version_string(),
                  "burner_groups": BURNER_GROUP_COUNT, "sweep_per_line": arguments.sweep,
                  "aborted_runs_total": sum(totals.values()), "outcomes_after_abort": totals,
                  "lines_wrong_without_abort": clean_failures, "verdict": verdict, "lines": results}
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"ABORT SAFETY {label}: {sum(totals.values())} aborted shapings -> correct {totals[OUTCOME_CORRECT]}, "
              f"no result {totals[OUTCOME_NO_RESULT]}, partial {totals[OUTCOME_PARTIAL]}, "
              f"WRONG {totals[OUTCOME_WRONG]} => {verdict.upper()} "
              f"-> {report_path}")
        if arguments.control:
            return 0 if verdict == "unsafe" else 1
        return 0 if verdict != "unsafe" and clean_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"test_abort_safety main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
