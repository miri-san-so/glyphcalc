#!/usr/bin/env python3
"""Test runner for the v2-syntax prototype fonts (research/v2-syntax.md).

Usage:
    python3 run_v2syntax.py --preset full                  # build + test the prototype
    python3 run_v2syntax.py --preset chains_int --rods 60  # with overrides
    python3 run_v2syntax.py --shipped Regular              # validate runner + oracle on the shipped font
    python3 run_v2syntax.py --baseline                     # misread suite on the shipped v1/D36 fonts

Checks: misread suite + RT1 cases against the oracle (and the hand-written expectations for the
"full" preset), random valid chains, random x and /, adversarial random strings. Every shaping must
be abort-free and decode to exactly the oracle's rendering. Metrics: growth ratio, sizes, HarfBuzz
time per line, an ops estimate per expression (nested calls of forward lookups, the HarfBuzz 2.6.4
budget unit) and a sanitizer work estimate (Coverage/ClassDef bytes checked per reference).
"""

import argparse
import difflib
import json
import os
import random
import re
import statistics
import sys
import time

import syntax_constants as names
from syntax_constants import constants
import misread_cases
import oracle_v2
import rt1_cases
import testlib

from fontTools.ttLib import TTFont

PRESET_CHAINS_INT = "chains_int"
PRESET_PAIRS_DEC = "pairs_dec"
PRESET_FULL = "full"
PRESET_V1EQUIV = "v1equiv"
PRESETS = {
    PRESET_CHAINS_INT: {"fraction_digits": 0, "chain_operands": 4, "negative_first": True,
                        "hyphen_guard": True, "sign_guard": True},
    PRESET_PAIRS_DEC: {"fraction_digits": 8, "chain_operands": 2, "negative_first": True,
                       "hyphen_guard": True, "sign_guard": True},
    PRESET_FULL: {"fraction_digits": 8, "chain_operands": 4, "negative_first": True,
                  "hyphen_guard": True, "sign_guard": True},
    PRESET_V1EQUIV: {"fraction_digits": 0, "chain_operands": 2, "negative_first": False,
                     "hyphen_guard": False, "sign_guard": False},
}
# The hand-written misread expectations are stated for exactly these widths.
HAND_FRACTION_DIGITS = 8
HAND_CHAIN_OPERANDS = 4
HAND_INTEGER_DIGITS = 160

SHIPPED_ADDSUB_DIGITS = 169
SHIPPED_FONTS = {
    constants.STYLE_REGULAR: (constants.TTF_PATH, constants.DISPLAY_MAP_PATH, constants.BOUNDARY_LOOSE),
    constants.STYLE_STRICT: (constants.STRICT_TTF_PATH, constants.STRICT_DISPLAY_MAP_PATH, constants.BOUNDARY_STRICT),
}
ADVERSARIAL_ALPHABET = "0123456789+-\u2212.,= \u00d7\u00f7*/ae:\u00a0"
ADDITIVE_OPERATORS = constants.CHAR_PLUS + constants.CHAR_HYPHEN + constants.CHAR_MINUS
MULDIV_OPERATORS = "*\u00d7/\u00f7"
FEATURE_TAG = "rlig"
MESSAGE_PATTERN = re.compile(r"^(start|end) lookup (\d+) feature '" + FEATURE_TAG + "'$")
MESSAGE_START = "start"
FORWARD_TYPES = (5, 6)
EXTENSION_TYPE = 7
GLUE_POSITION = 0
PACKED_UNIT = "1+1= "
PACKED_COPIES = 200
TIMING_REPEATS = 15
MAX_EXAMPLES = 20
HB264_OPS_FACTOR = 64
HB264_OPS_MINIMUM = 1024
SANITIZER_FACTOR_NEW = 64
SANITIZER_FACTOR_OLD = 8
KEY_FAILURES = "failures"
KEY_CHECKED = "checked"
KEY_ABORTS = "aborts"
SHORTEST_INPUTS = ("1+1=", "-1+1=", "1.5+1=", "1+1+1+1=", "1*2=", "7/3=")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--preset", choices=sorted(PRESETS), default=PRESET_FULL)
        parser.add_argument("--rods", type=int, default=None, help="total rod count (default 169)")
        parser.add_argument("--fraction", type=int, default=None, help="override F")
        parser.add_argument("--chain", type=int, default=None, help="override M")
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=None)
        parser.add_argument("--shipped", choices=sorted(SHIPPED_FONTS), default=None,
                            help="test a shipped v1/D36 font with the features-off oracle")
        parser.add_argument("--baseline", action="store_true", help="misread suite on the shipped fonts")
        parser.add_argument("--random", type=int, default=3000, help="random valid lines")
        parser.add_argument("--adversarial", type=int, default=30000, help="adversarial random strings")
        parser.add_argument("--seed", type=int, default=2026)
        parser.add_argument("--no-metrics", action="store_true")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


# ---------------------------------------------------------------------------
# Shaping and checking
# ---------------------------------------------------------------------------
class FontUnderTest:
    """A shaper, its display map and the oracle it must match."""

    def __init__(self, font_path, display_path, oracle, lookup_names=None):
        """Load the font and the display map.

        Args:
            font_path: TTF path.
            display_path: display-map JSON path.
            oracle: OracleV2 (or testlib.Oracle) instance.
            lookup_names: optional list of top-level lookup names in pipeline order.
        """
        try:
            self.font_path = font_path
            self.shaper = testlib.HarfBuzzShaper(font_path)
            _widths, self.display_map = testlib.load_display_map(display_path)
            self.oracle = oracle
            self.lookup_names = lookup_names
        except Exception as error:
            raise RuntimeError(f"FontUnderTest({font_path}) failed: {error}") from error

    def decode(self, text):
        """Shape and decode one line; return (decoded text, unknown glyph names, glyph count).

        Raises testlib.ShapingAborted on an abort.

        Args:
            text: input line.
        """
        try:
            glyph_names, clusters = self.shaper.shape(text)
            unknown = [name for name in glyph_names if name not in self.display_map
                       and name not in testlib.SOURCE_CHARACTER_GLYPHS]
            decoded = testlib.decode_glyphs(glyph_names, clusters, text, self.display_map)
            return decoded, unknown, len(glyph_names)
        except testlib.ShapingAborted:
            raise
        except Exception as error:
            raise RuntimeError(f"decode({text[:40]!r}) failed: {error}") from error

    def check(self, text, expected=None):
        """Return None if the line renders as expected, else a failure description.

        Args:
            text: input line.
            expected: expected rendering (default: the oracle's).
        """
        try:
            if expected is None:
                expected = self.oracle.render(text)
            try:
                decoded, unknown, _count = self.decode(text)
            except testlib.ShapingAborted:
                return {"text": text, "expected": expected, "got": "ABORT"}
            if unknown or constants.DISPLAY_UNFINISHED in decoded or decoded != expected:
                return {"text": text, "expected": expected, "got": decoded, "unknown": unknown[:5]}
            return None
        except Exception as error:
            raise RuntimeError(f"check({text[:40]!r}) failed: {error}") from error


def run_suite(font_under_test, lines, label, expected_lines=None):
    """Check many lines; return a result dictionary.

    Args:
        font_under_test: FontUnderTest.
        lines: input lines.
        label: suite name.
        expected_lines: optional list of expected renderings (default: the oracle's).
    """
    try:
        failures = []
        aborts = 0
        for index, text in enumerate(lines):
            expected = expected_lines[index] if expected_lines is not None else None
            failure = font_under_test.check(text, expected)
            if failure is not None:
                aborts += failure["got"] == "ABORT"
                failures.append(failure)
        return {"suite": label, KEY_CHECKED: len(lines), KEY_FAILURES: len(failures), KEY_ABORTS: aborts,
                "examples": failures[:MAX_EXAMPLES]}
    except Exception as error:
        raise RuntimeError(f"run_suite({label}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Line generators
# ---------------------------------------------------------------------------
def random_operand(random_source, integer_digits, fraction_digits):
    """Return a random + / - operand (integer part, optional fraction).

    Args:
        random_source: random.Random.
        integer_digits: WI.
        fraction_digits: F (0: no fraction).
    """
    try:
        integer_part = testlib.random_number_text(random_source, testlib.random_length(random_source, integer_digits))
        if fraction_digits and random_source.random() < 0.5:
            fraction_length = testlib.random_length(random_source, fraction_digits)
            return integer_part + names.CHAR_POINT + testlib.random_number_text(random_source, fraction_length)
        return integer_part
    except Exception as error:
        raise RuntimeError(f"random_operand failed: {error}") from error


def random_chain(random_source, settings):
    """Return a random well-formed + / - chain of 2..M operands (it may still hit a guard).

    Args:
        random_source: random.Random.
        settings: dict with integer_digits, fraction_digits, chain_operands, negative_first.
    """
    try:
        operand_count = random_source.randint(2, max(2, settings["chain_operands"]))
        pieces = []
        if settings["negative_first"] and random_source.random() < 0.3:
            pieces.append(random_source.choice(names.SIGN_CHARS))
        for index in range(operand_count):
            if index:
                pieces.append(random_source.choice(ADDITIVE_OPERATORS))
            pieces.append(random_operand(random_source, settings["integer_digits"], settings["fraction_digits"]))
        return "".join(pieces) + constants.CHAR_EQUAL
    except Exception as error:
        raise RuntimeError(f"random_chain failed: {error}") from error


def random_valid_lines(random_source, settings, count):
    """Return random valid-looking lines: chains, x and / expressions, and multi-expression lines.

    Args:
        random_source: random.Random.
        settings: dict (see random_chain).
        count: number of lines.
    """
    try:
        widths = testlib.OperandWidths(names.DEFAULT_MUL_DIGITS, settings["integer_digits"])
        lines = []
        for _index in range(count):
            style = random_source.random()
            if style < 0.6:
                lines.append(random_chain(random_source, settings))
            elif style < 0.75:
                lines.append(testlib.random_expression(random_source, widths, MULDIV_OPERATORS))
            else:
                parts = []
                for _part in range(random_source.randint(2, 3)):
                    if random_source.random() < 0.7:
                        parts.append(random_chain(random_source, settings))
                    else:
                        parts.append(testlib.random_expression(random_source, widths, MULDIV_OPERATORS))
                prefix = random_source.choice(("", "a ", " ", "x="))
                lines.append(prefix + " ".join(parts))
        return lines
    except Exception as error:
        raise RuntimeError(f"random_valid_lines failed: {error}") from error


def adversarial_lines(random_source, count):
    """Return random strings over the adversarial alphabet (lengths 1..16).

    Args:
        random_source: random.Random.
        count: number of lines.
    """
    try:
        return ["".join(random_source.choice(ADVERSARIAL_ALPHABET) for _ in range(random_source.randint(1, 16)))
                for _index in range(count)]
    except Exception as error:
        raise RuntimeError(f"adversarial_lines failed: {error}") from error


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def top_level_lookup_info(font_path):
    """Return a list of (lookup index, inner lookup type) for the rlig feature, in pipeline order.

    Args:
        font_path: TTF path.
    """
    try:
        gsub = TTFont(font_path)["GSUB"].table
        indices = []
        for record in gsub.FeatureList.FeatureRecord:
            if record.FeatureTag == FEATURE_TAG:
                indices = list(record.Feature.LookupListIndex)
                break
        info = []
        for lookup_index in indices:
            lookup = gsub.LookupList.Lookup[lookup_index]
            inner_type = lookup.SubTable[0].ExtensionLookupType if lookup.LookupType == EXTENSION_TYPE \
                else lookup.LookupType
            info.append((lookup_index, inner_type))
        return info
    except Exception as error:
        raise RuntimeError(f"top_level_lookup_info failed: {error}") from error


class OpsCounter:
    """Estimates nested-lookup calls per shaping from buffer diffs around each forward lookup."""

    def __init__(self, font_under_test):
        """Prepare lookup tables and the GLUE alphabet.

        Args:
            font_under_test: FontUnderTest.
        """
        try:
            self.font_under_test = font_under_test
            info = top_level_lookup_info(font_under_test.font_path)
            self.forward_indices = {lookup_index for lookup_index, inner_type in info if inner_type in FORWARD_TYPES}
            self.glue_index = info[GLUE_POSITION][0]
            names_list = font_under_test.lookup_names or [f"L{position}" for position in range(len(info))]
            self.index_names = {lookup_index: names_list[position] if position < len(names_list) else f"L{position}"
                                for position, (lookup_index, _type) in enumerate(info)}
            cmap_glyphs = set(TTFont(font_under_test.font_path).getBestCmap().values())
            glyph_names = font_under_test.shaper.glyph_names
            self.covered_ids = {glyph_id for glyph_id, name in enumerate(glyph_names) if name in cmap_glyphs}
            self.buffer = None
            self.last_snapshot = None
            self.pending = {}
            self.per_lookup = {}
        except Exception as error:
            raise RuntimeError(f"OpsCounter init failed: {error}") from error

    def snapshot(self):
        """Return the glyph ids of the buffer right now."""
        try:
            return [info.codepoint for info in self.buffer.glyph_infos]
        except Exception as error:
            raise RuntimeError(f"snapshot failed: {error}") from error

    def count_changes(self, before, after):
        """Return the estimated nested calls between two snapshots of a forward lookup.

        Args:
            before: glyph ids before the lookup.
            after: glyph ids after it.
        """
        try:
            if len(before) == len(after):
                return sum(1 for old, new in zip(before, after) if old != new)
            matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
            total = 0
            for tag, start_a, end_a, _start_b, _end_b in matcher.get_opcodes():
                if tag == "replace":
                    total += end_a - start_a
                elif tag in ("insert", "delete"):
                    total += 1
            return total
        except Exception as error:
            raise RuntimeError(f"count_changes failed: {error}") from error

    def on_message(self, message):
        """HarfBuzz message callback.

        Args:
            message: message text.
        """
        try:
            match = MESSAGE_PATTERN.match(message)
            if match:
                lookup_index = int(match.group(2))
                if match.group(1) == MESSAGE_START:
                    self.pending[lookup_index] = self.last_snapshot or self.snapshot()
                else:
                    after = self.snapshot()
                    before = self.pending.pop(lookup_index, None)
                    self.last_snapshot = after
                    if before is not None:
                        if lookup_index == self.glue_index:
                            calls = sum(1 for left, right in zip(before, before[1:])
                                        if left in self.covered_ids and right in self.covered_ids)
                        elif lookup_index in self.forward_indices:
                            calls = self.count_changes(before, after)
                        else:
                            calls = 0
                        name = self.index_names.get(lookup_index, str(lookup_index))
                        self.per_lookup[name] = self.per_lookup.get(name, 0) + calls
            return True
        except Exception as error:
            raise RuntimeError(f"on_message failed: {error}") from error

    def measure(self, text):
        """Return (total estimated nested calls, per-lookup dict, aborted flag) for one line.

        Args:
            text: input line.
        """
        try:
            uharfbuzz = self.font_under_test.shaper.uharfbuzz
            buffer = uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            self.buffer = buffer
            self.last_snapshot = None
            self.pending = {}
            self.per_lookup = {}
            buffer.set_message_func(self.on_message)
            aborted = False
            try:
                uharfbuzz.shape(self.font_under_test.shaper.font, buffer, {}, shapers=[testlib.HB_OT_SHAPER])
            except (MemoryError, RuntimeError):
                aborted = True
            self.buffer = None
            return sum(self.per_lookup.values()), dict(self.per_lookup), aborted
        except Exception as error:
            raise RuntimeError(f"measure({text[:40]!r}) failed: {error}") from error


def coverage_bytes(glyph_ids):
    """Return the compiled size of the smaller Coverage format for a set of glyph ids.

    Args:
        glyph_ids: iterable of glyph ids.
    """
    try:
        ordered = sorted(set(glyph_ids))
        if not ordered:
            return 4
        ranges = 1 + sum(1 for left, right in zip(ordered, ordered[1:]) if right != left + 1)
        return min(4 + 2 * len(ordered), 4 + 6 * ranges)
    except Exception as error:
        raise RuntimeError(f"coverage_bytes failed: {error}") from error


def classdef_bytes(class_map, glyph_id_of):
    """Return the compiled size of the smaller ClassDef format.

    Args:
        class_map: dict glyph name -> class value.
        glyph_id_of: function glyph name -> id.
    """
    try:
        items = sorted((glyph_id_of(name), value) for name, value in class_map.items() if value)
        if not items:
            return 6
        runs = 1 + sum(1 for (left_id, left_value), (right_id, right_value) in zip(items, items[1:])
                       if right_id != left_id + 1 or right_value != left_value)
        return min(6 + 2 * (items[-1][0] - items[0][0] + 1), 4 + 6 * runs)
    except Exception as error:
        raise RuntimeError(f"classdef_bytes failed: {error}") from error


def sanitizer_work_estimate(font_path):
    """Return a dict estimating sanitizer work: Coverage/ClassDef bytes checked per reference.

    Every LookupList entry is walked (aliases count again, as in HarfBuzz); each subtable adds the
    bytes of every Coverage and ClassDef it references, plus 2 bytes per glyph/offset array entry.

    Args:
        font_path: TTF path.
    """
    try:
        font = TTFont(font_path)
        gsub = font["GSUB"].table
        glyph_id_of = font.getGlyphID
        total = 0
        subtables = 0
        for lookup in gsub.LookupList.Lookup:
            for subtable in lookup.SubTable:
                inner = subtable.ExtSubTable if lookup.LookupType == EXTENSION_TYPE else subtable
                subtables += 1
                total += subtable_work(inner, glyph_id_of)
        gsub_bytes = len(font.reader["GSUB"]) if font.reader is not None else 0
        return {"work_bytes": total, "subtables_walked": subtables, "gsub_bytes": gsub_bytes,
                "work_per_budget_64x_percent": round(100 * total / (SANITIZER_FACTOR_NEW * gsub_bytes), 2),
                "work_per_budget_8x_percent": round(100 * total / (SANITIZER_FACTOR_OLD * gsub_bytes), 2)}
    except Exception as error:
        raise RuntimeError(f"sanitizer_work_estimate({font_path}) failed: {error}") from error


def subtable_work(subtable, glyph_id_of):
    """Return the estimated checked bytes of one (unwrapped) GSUB subtable.

    Args:
        subtable: fontTools otTables subtable.
        glyph_id_of: function glyph name -> id.
    """
    try:
        work = 8
        for attribute in ("Coverage", "BacktrackCoverage", "InputCoverage", "LookAheadCoverage"):
            value = getattr(subtable, attribute, None)
            if value is None:
                continue
            coverages = value if isinstance(value, list) else [value]
            for coverage in coverages:
                work += 2 + coverage_bytes(glyph_id_of(name) for name in coverage.glyphs)
        for attribute in ("BacktrackClassDef", "InputClassDef", "LookAheadClassDef", "ClassDef"):
            value = getattr(subtable, attribute, None)
            if value is not None:
                work += 2 + classdef_bytes(value.classDefs, glyph_id_of)
        for attribute in ("mapping", "alternates", "ligatures"):
            value = getattr(subtable, attribute, None)
            if value:
                work += 2 * len(value)
        for attribute in ("Substitute", "SubstLookupRecord", "ChainSubRuleSet", "ChainSubClassSet"):
            value = getattr(subtable, attribute, None)
            if value:
                work += 2 * len(value)
        return work
    except Exception as error:
        raise RuntimeError(f"subtable_work failed: {error}") from error


def median_time_microseconds(font_under_test, text):
    """Return the median HarfBuzz shaping time of one line in microseconds.

    Args:
        font_under_test: FontUnderTest.
        text: input line.
    """
    try:
        samples = []
        for _repeat in range(TIMING_REPEATS):
            started = time.perf_counter()
            font_under_test.shaper.shape_full(text)
            samples.append((time.perf_counter() - started) * 1e6)
        return round(statistics.median(samples), 1)
    except Exception as error:
        raise RuntimeError(f"median_time_microseconds failed: {error}") from error


def metric_lines(settings):
    """Return the named timing/ops lines for these widths.

    Args:
        settings: dict with integer_digits, fraction_digits, chain_operands.
    """
    try:
        integer_digits = settings["integer_digits"]
        fraction_digits = settings["fraction_digits"]
        operand_count = min(4, max(2, settings["chain_operands"]))
        wide = "9" * integer_digits + (names.CHAR_POINT + "9" * fraction_digits if fraction_digits else "")
        return {
            "12+30=": "12+30=",
            "1.5+2.25=": "1.5+2.25=",
            "1+2+3+4=": "1+2+3+4=",
            "-3+5=": "-3+5=",
            "WI+WI": "9" * integer_digits + "+" + "1" * integer_digits + "=",
            "chain_wide_decimals": constants.CHAR_PLUS.join([wide] * operand_count) + constants.CHAR_EQUAL,
            "1*2=": "1*2=",
            "7/3=": "7/3=",
        }
    except Exception as error:
        raise RuntimeError(f"metric_lines failed: {error}") from error


def collect_metrics(font_under_test, settings, stats):
    """Return growth, timing, ops and sanitizer metrics.

    Args:
        font_under_test: FontUnderTest.
        settings: dict (see metric_lines).
        stats: build statistics dict (may be empty for shipped fonts).
    """
    try:
        growth = {}
        for text in SHORTEST_INPUTS:
            glyph_names, _clusters, _ok = font_under_test.shaper.shape_full(" " + text) \
                if font_under_test.oracle.boundary_mode == constants.BOUNDARY_STRICT else \
                font_under_test.shaper.shape_full(text)
            input_length = len(text) + (1 if font_under_test.oracle.boundary_mode == constants.BOUNDARY_STRICT else 0)
            growth[text] = round(len(glyph_names) / input_length, 2)
        counter = OpsCounter(font_under_test)
        timing, ops = {}, {}
        strict_prefix = " " if font_under_test.oracle.boundary_mode == constants.BOUNDARY_STRICT else ""
        for label, bare_text in metric_lines(settings).items():
            text = strict_prefix + bare_text
            timing[label] = median_time_microseconds(font_under_test, text)
            total, per_lookup, aborted = counter.measure(text)
            budget = max(HB264_OPS_FACTOR * len(text), HB264_OPS_MINIMUM)
            ops[label] = {"nested_calls": total, "hb264_budget": budget, "aborted": aborted,
                          "per_lookup": per_lookup}
        packed = PACKED_UNIT * PACKED_COPIES
        total, per_lookup, aborted = counter.measure(packed)
        ops["packed_200x_1+1="] = {"nested_calls_per_expression": round(total / PACKED_COPIES, 1),
                                   "hb264_budget_per_expression": HB264_OPS_FACTOR * len(PACKED_UNIT),
                                   "aborted": aborted, "per_lookup": per_lookup}
        timing["packed_200x_1+1="] = median_time_microseconds(font_under_test, packed)
        return {"growth_ratio": growth, "max_growth_ratio": max(growth.values()),
                "median_time_us": timing, "ops_estimate": ops,
                "sanitizer_estimate": sanitizer_work_estimate(font_under_test.font_path),
                "sanitizer_estimate_shipped_regular": sanitizer_work_estimate(constants.TTF_PATH),
                "build": stats}
    except Exception as error:
        raise RuntimeError(f"collect_metrics failed: {error}") from error


# ---------------------------------------------------------------------------
# Modes
# ---------------------------------------------------------------------------
def fixed_lines(oracle_settings_full):
    """Return (misread lines, RT1 lines) to check against the oracle.

    Args:
        oracle_settings_full: unused placeholder kept for symmetry (the oracle decides).
    """
    try:
        misread = [case[0] for case in misread_cases.MISREAD_CASES]
        rt1 = [case[0] for case in rt1_cases.RT1_CASES] + rt1_cases.strict_split_lines()
        return misread, rt1
    except Exception as error:
        raise RuntimeError(f"fixed_lines failed: {error}") from error


def run_all_checks(font_under_test, settings, seed, random_count, adversarial_count, hand_check):
    """Run every suite on one font; return the list of suite results.

    Args:
        font_under_test: FontUnderTest.
        settings: dict (see random_chain).
        seed: random seed.
        random_count: number of random valid lines.
        adversarial_count: number of adversarial lines.
        hand_check: also check the hand-written misread expectations.
    """
    try:
        random_source = random.Random(seed)
        misread, rt1 = fixed_lines(None)
        results = [run_suite(font_under_test, misread, "misread_vs_oracle"),
                   run_suite(font_under_test, rt1, "rt1_vs_oracle")]
        if hand_check:
            mode = misread_cases.LOOSE if font_under_test.oracle.boundary_mode == constants.BOUNDARY_LOOSE \
                else misread_cases.STRICT
            expected = [misread_cases.expected_line(case, mode) for case in misread_cases.MISREAD_CASES]
            results.append(run_suite(font_under_test, misread, "misread_vs_hand", expected))
        results.append(run_suite(font_under_test, random_valid_lines(random_source, settings, random_count),
                                 "random_valid"))
        results.append(run_suite(font_under_test, adversarial_lines(random_source, adversarial_count),
                                 "adversarial"))
        return results
    except Exception as error:
        raise RuntimeError(f"run_all_checks failed: {error}") from error


def print_summary(label, results, metrics):
    """Print a short summary.

    Args:
        label: run label.
        results: suite results.
        metrics: metrics dict or None.
    """
    try:
        print(f"== {label}")
        for result in results:
            print(f"  {result['suite']:20s} {result[KEY_CHECKED]:7d} checked  {result[KEY_FAILURES]:5d} failures"
                  f"  {result[KEY_ABORTS]} aborts")
            for example in result["examples"][:MAX_EXAMPLES]:
                print(f"      {example['text']!r}: expected {example['expected']!r}, got {example['got']!r}")
        if metrics:
            print(f"  max growth {metrics['max_growth_ratio']}x  {metrics['growth_ratio']}")
            print(f"  time us {metrics['median_time_us']}")
            print("  ops " + json.dumps({key: value.get("nested_calls", value.get("nested_calls_per_expression"))
                                         for key, value in metrics["ops_estimate"].items()}))
            print(f"  sanitizer {metrics['sanitizer_estimate']}")
            print(f"  sanitizer shipped Regular {metrics['sanitizer_estimate_shipped_regular']}")
    except Exception as error:
        raise RuntimeError(f"print_summary failed: {error}") from error


def write_report(file_name, payload):
    """Write a JSON report into REPORTS_DIR.

    Args:
        file_name: file name.
        payload: JSON-serialisable data.
    """
    try:
        os.makedirs(names.REPORTS_DIR, exist_ok=True)
        path = os.path.join(names.REPORTS_DIR, file_name)
        with open(path, "w", encoding="utf-8") as report_file:
            json.dump(payload, report_file, indent=1, ensure_ascii=False)
        return path
    except Exception as error:
        raise RuntimeError(f"write_report({file_name}) failed: {error}") from error


def run_shipped(arguments):
    """Validate the runner and the features-off oracle on a shipped v1/D36 font.

    Args:
        arguments: parsed arguments.
    """
    try:
        font_path, display_path, boundary_mode = SHIPPED_FONTS[arguments.shipped]
        oracle = oracle_v2.make_oracle(boundary_mode, SHIPPED_ADDSUB_DIGITS, 0, 2, ())
        font_under_test = FontUnderTest(font_path, display_path, oracle, list(constants.TOP_LEVEL_LOOKUPS))
        settings = {"integer_digits": SHIPPED_ADDSUB_DIGITS, "fraction_digits": 0, "chain_operands": 2,
                    "negative_first": False}
        results = run_all_checks(font_under_test, settings, arguments.seed, arguments.random,
                                 arguments.adversarial, False)
        metrics = None if arguments.no_metrics else collect_metrics(font_under_test, settings, {})
        label = f"shipped-{arguments.shipped}"
        print_summary(label, results, metrics)
        write_report(f"{label}.json", {"results": results, "metrics": metrics})
        return sum(result[KEY_FAILURES] for result in results)
    except Exception as error:
        raise RuntimeError(f"run_shipped failed: {error}") from error


def run_baseline():
    """Record what the shipped fonts show for every misread case, flagging v2 misreads."""
    try:
        rows = []
        flagged = 0
        for style, (font_path, display_path, boundary_mode) in SHIPPED_FONTS.items():
            oracle = oracle_v2.make_oracle(boundary_mode, SHIPPED_ADDSUB_DIGITS, 0, 2, ())
            font_under_test = FontUnderTest(font_path, display_path, oracle)
            mode = misread_cases.LOOSE if boundary_mode == constants.BOUNDARY_LOOSE else misread_cases.STRICT
            full_oracle = oracle_v2.make_oracle(boundary_mode, HAND_INTEGER_DIGITS, HAND_FRACTION_DIGITS,
                                                HAND_CHAIN_OPERANDS, names.ALL_FEATURES)
            for case in misread_cases.MISREAD_CASES:
                text = case[0]
                try:
                    shown, _unknown, _count = font_under_test.decode(text)
                except testlib.ShapingAborted:
                    shown = "ABORT"
                v2_expected = misread_cases.expected_line(case, mode)
                computes = shown != text
                # A misread: the current font (== its features-off oracle, validated by --shipped)
                # shows a result at an '=' where v2 shows a different result or none at all.
                v2_results = set(full_oracle.expressions(text))
                misread = computes and any(found not in v2_results for found in oracle.expressions(text))
                flagged += misread
                rows.append({"style": style, "input": text, "current_font_shows": shown,
                             "v2_expected": v2_expected, "current_misread": misread,
                             "v2_new_result": (not computes) and v2_expected != text, "reason": case[3]})
        path = write_report("baseline_misread.json", {"flagged_misreads": flagged, "rows": rows})
        print(f"baseline: {flagged} current-font misreads -> {path}")
        for row in rows:
            if row["current_misread"]:
                print(f"  {row['style']:8s} {row['input']!r} shows {row['current_font_shows']!r}"
                      f" (v2: {row['v2_expected']!r})")
        return 0
    except Exception as error:
        raise RuntimeError(f"run_baseline failed: {error}") from error


def run_prototype(arguments):
    """Build the prototype font for a preset and run every check.

    Args:
        arguments: parsed arguments.
    """
    try:
        import build_v2syntax
        import inventory_v2syntax

        options = dict(PRESETS[arguments.preset])
        if arguments.fraction is not None:
            options["fraction_digits"] = arguments.fraction
        if arguments.chain is not None:
            options["chain_operands"] = arguments.chain
        if arguments.rods is not None:
            options["rod_count"] = arguments.rods
        if arguments.boundary is not None:
            options["boundary_mode"] = arguments.boundary
        params = inventory_v2syntax.SyntaxParams(**options)
        label = f"{arguments.preset}-{params.boundary_mode}"
        output_dir = os.path.join(names.SCRATCH_DIR, label)
        os.makedirs(output_dir, exist_ok=True)
        built = build_v2syntax.build_font_v2(params, output_dir)
        oracle = oracle_v2.make_oracle(params.boundary_mode, params.integer_digits, params.fraction_digits,
                                       params.chain_operands, params.features())
        stats = built.get("stats", {})
        lookup_names = stats.get("top_level_lookups")
        lookup_names = lookup_names if isinstance(lookup_names, (list, tuple)) else None
        font_under_test = FontUnderTest(built["ttf"], built["display"], oracle, lookup_names)
        settings = {"integer_digits": params.integer_digits, "fraction_digits": params.fraction_digits,
                    "chain_operands": params.chain_operands, "negative_first": params.negative_first}
        hand_check = (arguments.preset == PRESET_FULL and params.fraction_digits == HAND_FRACTION_DIGITS
                      and params.chain_operands == HAND_CHAIN_OPERANDS
                      and params.integer_digits == HAND_INTEGER_DIGITS)
        results = run_all_checks(font_under_test, settings, arguments.seed, arguments.random,
                                 arguments.adversarial, hand_check)
        metrics = None if arguments.no_metrics else collect_metrics(font_under_test, settings, stats)
        print_summary(label, results, metrics)
        write_report(f"{label}.json", {"params": options, "integer_digits": params.integer_digits,
                                       "results": results, "metrics": metrics})
        return sum(result[KEY_FAILURES] for result in results)
    except Exception as error:
        raise RuntimeError(f"run_prototype failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        if arguments.baseline:
            return run_baseline()
        if arguments.shipped:
            return 1 if run_shipped(arguments) else 0
        return 1 if run_prototype(arguments) else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
