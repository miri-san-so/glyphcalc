"""Shared checker helpers of the `=?` prototype: display map with a sentinel, per-expression analysis."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
import build_qmark_font  # noqa: E402
from testlib import constants  # noqa: E402

HIDDEN_DISPLAYS = ("", constants.DISPLAY_UNFINISHED)


def qmark_names():
    """Return the set of glyph names that draw as `=?`."""
    try:
        return set(build_qmark_font.qmark_glyph_names())
    except Exception as error:
        raise RuntimeError(f"qmark_names failed: {error}") from error


def load_sentinel_display(display_path):
    """Return (widths, display map) where every `=?` glyph decodes as '=' plus the sentinel.

    Args:
        display_path: the .display.json of a qmark font.
    """
    try:
        widths, display_map = testlib.load_display_map(display_path)
        for name in qmark_names():
            if display_map.get(name) != qc.DISPLAY_EQ_QMARK:
                raise ValueError(f"{name} does not display as =? in {display_path}")
            display_map[name] = qc.DISPLAY_EQ_SENTINEL
        if display_map.get(qc.GLYPH_EQ_SHOWN) != qc.DISPLAY_EQ_PLAIN:
            raise ValueError("eqShown does not display as =")
        return widths, display_map
    except Exception as error:
        raise RuntimeError(f"load_sentinel_display({display_path}) failed: {error}") from error


def raw_glyph_names():
    """Return the glyph names of characters that nothing has substituted yet."""
    try:
        names = set(constants.DIGIT_NAMES) | set(constants.RAW_GLYPH_CHARS) | set(constants.TEXT_GLYPH_CHARS)
        names |= {constants.NOTDEF, constants.GLYPH_SPACE, constants.GLYPH_COMBINING_MARK}
        return names | set(constants.SPACE_STATE_GLYPHS)
    except Exception as error:
        raise RuntimeError(f"raw_glyph_names failed: {error}") from error


def candidate_reason(text, end_index, oracle, widths):
    """Return why an expression ending at text[end_index-1] == '=' is not a valid expression.

    Args:
        text: input line.
        end_index: index after the '='.
        oracle: testlib.Oracle.
        widths: OperandWidths.
    """
    try:
        for match in testlib.CANDIDATE_PATTERN.finditer(text):
            if match.end() != end_index:
                continue
            left, operator_char, right = match.group(1), match.group(2), match.group(3)
            limit = testlib.operand_width(widths, operator_char)
            if operator_char in testlib.DIV_OPERATORS:
                if len(left) > limit:
                    return qc.REASON_OVER_WIDTH
                if len(right) != 1:
                    return qc.REASON_DIV_B
            elif len(left) > limit or len(right) > limit:
                return qc.REASON_OVER_WIDTH
            return qc.REASON_GUARD
        return qc.REASON_UNMATCHED
    except Exception as error:
        raise RuntimeError(f"candidate_reason failed: {error}") from error


def analyse(names, clusters, text, display_map, oracle, widths):
    """Analyse one shaped line.

    Returns a dict: stripped (decoded text without sentinels), qmarks (list of {cluster, reason,
    valid}), expressions (per oracle-valid expression: eq glyph name, result shown, state), touched
    (any non-raw glyph left in the output).

    Args:
        names: shaped glyph names.
        clusters: cluster per glyph.
        text: input line.
        display_map: sentinel display map.
        oracle: testlib.Oracle.
        widths: OperandWidths.
    """
    try:
        decoded = testlib.decode_glyphs(names, clusters, text, display_map)
        result_glyphs = display_map.get(testlib.RESULT_GLYPHS_KEY, frozenset())
        qmark_set = qmark_names()
        valid_ends = {end: result for end, result in oracle.expressions(text)}
        qmarks = []
        for index, name in enumerate(names):
            if name in qmark_set:
                end = clusters[index] + 1
                valid = end in valid_ends
                qmarks.append({"cluster": clusters[index], "glyph": name, "valid": valid,
                               "reason": qc.REASON_VALID if valid else candidate_reason(text, end, oracle, widths)})
        eq_by_cluster = {}
        for index, name in enumerate(names):
            if name in qmark_set or name == qc.GLYPH_EQ_SHOWN or name == constants.GLYPH_EQUAL:
                eq_by_cluster.setdefault(clusters[index], index)
        expressions = []
        for end, result in valid_ends.items():
            eq_index = eq_by_cluster.get(end - 1)
            eq_name = None if eq_index is None else names[eq_index]
            shown = False
            if eq_index is not None:
                cursor = eq_index + 1
                while cursor < len(names) and display_map.get(names[cursor], "") in HIDDEN_DISPLAYS:
                    cursor += 1
                shown = cursor < len(names) and names[cursor] in result_glyphs
            if eq_name is None:
                state = "eq_glyph_missing"
            elif shown:
                state = qc.EQ_STATE_SHOWN_QMARK if eq_name in qmark_set else qc.EQ_STATE_SHOWN_OK
            elif eq_name in qmark_set:
                state = qc.EQ_STATE_SIGNAL
            elif eq_name == qc.GLYPH_EQ_SHOWN:
                state = qc.EQ_STATE_SHOWN_NO_RESULT
            else:
                state = qc.EQ_STATE_BARE
            expressions.append({"end": end, "eq": eq_name, "shown": shown, "state": state})
        raw = raw_glyph_names()
        return {"stripped": decoded.replace(qc.QMARK_SENTINEL, ""), "qmarks": qmarks, "expressions": expressions,
                "touched": any(name not in raw for name in names)}
    except Exception as error:
        raise RuntimeError(f"analyse({text[:40]!r}) failed: {error}") from error


def classify_stripped(stripped, text, oracle):
    """Return the abort-test outcome of the stripped text (CORRECT / NO RESULT / PARTIAL / WRONG).

    Args:
        stripped: decoded text without sentinels and hidden glyphs.
        text: input line.
        oracle: testlib.Oracle.
    """
    try:
        visible = test_abort_safety.visible_text(stripped, False)
        return test_abort_safety.classify(visible, text, oracle)
    except Exception as error:
        raise RuntimeError(f"classify_stripped failed: {error}") from error


def write_json(path, payload):
    """Write a JSON result file.

    Args:
        path: output path.
        payload: JSON-serialisable object.
    """
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as output_file:
            json.dump(payload, output_file, indent=1, ensure_ascii=False)
    except Exception as error:
        raise RuntimeError(f"write_json({path}) failed: {error}") from error
