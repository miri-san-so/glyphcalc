#!/usr/bin/env python3
"""RT6-A (red team round 6): attack the v3 TIERED RODS prototype (research/v3-tiers-v2.md, branch v3-tiers).

The tiers font is built with
    SOURCE_DATE_EPOCH=1798000000 python3 glyphcalc/src/build_font.py --tier1-digits 20 --output-dir DIR
and this script reads DIR from RT6_TIERS_DIR (default: the scratchpad build of the RT6 run).

Usage
    python3 research/artifacts/rt6/attack_tiers.py list
    python3 research/artifacts/rt6/attack_tiers.py <check> [<check> ...] [--styles Regular,Strict] [--jobs 3]

Checks
    oracle     uharfbuzz (in process): every corpus line of the tiers font against the Python oracle
               (glyphcalc/tests/testlib.py) AND against main's shipped v2.1 font (differential). Corpus groups:
               boundary (systematic operand lengths around W1 and W), late (3/4-operand chains where only a
               later operand overflows W1), carry (sums and differences that cross column W1+1), packed,
               interact (x, /, ss02 division, marks, ZWJ/ZWNJ, VS, ignorables, RTL, NBSP/ZWSP inside long
               operands), misread (non-expressions with long digit runs), random (fuzz straddling W1).
    sweep      per-op abort sweep on the real engines (rt4probe-<version>), tiers corpus, every budget inside
               EXPAND, UNHIDE, FETCH_1L..4L, SEAL and REVEAL, sampled elsewhere (--full: every budget)
    lencap     HarfBuzz 2.x output cap (max_len) and default-budget packed lines on every engine version
    engines    every real engine (rt4probe 2.6.4 .. 15.2.0) at its default budgets on the oracle corpus: tiers vs
               oracle vs main
    expandcaps how many max_len cuts of `lencap` land inside EXPAND (needs the truncated fonts from `sweep`)
    cgj        HarfBuzz 2.6.4 and CGJ inside an operand: is the output correct-looking?
    coretext   macOS CoreText (ctbatch) on the tiers corpus and on packed lines up to the growth cap
    decimal    the oracle's result of every computed single chain of the corpus against Python Decimal
    split      Firefox-style run splits (NBSP, ZWSP, 32,760-character pieces): every piece shaped on its own
    glyphs     the new glyphs: hd*/hpt*/hpad* draw exactly like the glyphs UNHIDE gives back (outline, advance,
               COLR in LCD), every other tier glyph is empty with zero advance, post (PDF) names
"""

import argparse
import concurrent.futures
import json
import os
import random
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TESTS = os.path.join(REPO, "glyphcalc", "tests")
sys.path.insert(0, TESTS)

import test_abort_engines  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

SCRATCH_DEFAULT = "/private/tmp/claude-501/s/017868631822/scratchpad"
SCRATCH = os.environ.get("RT6_SCRATCH", os.path.join(SCRATCH_DEFAULT, "rt6"))
TIERS_DIR = os.environ.get("RT6_TIERS_DIR", os.path.join(SCRATCH_DEFAULT, "fonts"))
MAIN_PROBES = "/Users/miri/Desktop/apps/font-calculator/glyphcalc/tests/hb_versions/build/abort/bin"
RESULTS = os.path.join(HERE, "results")

STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
SWEEP_VERSIONS = "2.6.4,14.2.1,15.2.0"
ALL_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
W1 = constants.PROTOTYPE_TIER1_DIGITS
W_FULL = constants.DEFAULT_ADDSUB_DIGITS
F_DIGITS = constants.DEFAULT_FRACTION_DIGITS

PLUS = "+"
HYPHEN = "-"
MINUS_SIGN = "\u2212"
TIMES = "\u00d7"
DIVIDE = "\u00f7"
SLASH = "/"
STAR = "*"
EQUAL = "="
POINT = "."
SPACE = " "
NBSP = "\u00a0"
ZWSP = "\u200b"
ZWJ = "\u200d"
ZWNJ = "\u200c"
WORD_JOINER = "\u2060"
SOFT_HYPHEN = "\u00ad"
CGJ = "\u034f"
VS15 = "\ufe0e"
VS16 = "\ufe0f"
LRM = "\u200e"
RLM = "\u200f"
COMBINING_ACUTE = "\u0301"
COMBINING_DIAERESIS = "\u0308"
COMBINING_KEYCAP = "\u20e3"
COMBINING_MACRON = "\u0304"
ARABIC_WORD = "\u0627\u0644\u0645\u062c\u0645\u0648\u0639"
HEBREW_WORD = "\u05e1\u05da"
ARABIC_INDIC_ONE = "\u0661"
DIGITS = "0123456789"
ADDITIVE_OPERATORS = (PLUS, HYPHEN, MINUS_SIGN)
CHAIN_OPERATORS = (PLUS, MINUS_SIGN)
SS02 = "ss02"
FEATURES_SS02 = {SS02: True}

GROUP_BOUNDARY = "boundary"
GROUP_LATE = "late"
GROUP_CARRY = "carry"
GROUP_PACKED = "packed"
GROUP_INTERACT = "interact"
GROUP_MISREAD = "misread"
GROUP_RANDOM = "random"
GROUP_SS02 = "ss02"

LOOKUP_EXPAND = constants.LOOKUP_EXPAND
LOOKUP_UNHIDE = constants.LOOKUP_UNHIDE
TIER_LOOKUPS = (LOOKUP_EXPAND, LOOKUP_UNHIDE, "FETCH_1L", "FETCH_2L", "FETCH_3L", "FETCH_4L")
DENSE_LOOKUPS = TIER_LOOKUPS + (constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL)

OUTCOME_CORRECT = test_abort_safety.OUTCOME_CORRECT
OUTCOME_WRONG = test_abort_safety.OUTCOME_WRONG
OUTCOME_PENDING = test_abort_safety.OUTCOME_PENDING
OUTCOMES = test_abort_safety.OUTCOMES
FAILURES_KEPT = 60
DEEP_RECURSION_LIMIT = 200000
DEEP_STACK_BYTES = 512 * 1024 * 1024
CHUNK_LINES = 200
BLOCK = constants.DISPLAY_PENDING
OVERFLOW_SHORT = "ovf1"

# Glyph families added by the tiers (research/v3-tiers-v2.md §2).
HIDDEN_DIGIT_PATTERN = re.compile(r"^hd(?P<operand>\d)(?P<sign>[PN])_(?P<value>\d)$")
HIDDEN_POINT_PATTERN = re.compile(r"^hpt(?P<operand>\d)$")
HIDDEN_PAD_PATTERN = re.compile(r"^hpad(?P<operand>\d)$")
TIER_INTERNAL_PATTERN = re.compile(r"^(ovf1|topL|topLX|vL|nrXL|rvL.*)$")


# --------------------------------------------------------------------------------------------- helpers


def ensure_dir(path):
    """Create a directory if needed and return it.

    Args:
        path: directory path.
    """
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except Exception as error:
        raise RuntimeError(f"ensure_dir({path}) failed: {error}") from error


def tiers_paths(style):
    """Return the artefact paths of the tiers build of one style.

    Args:
        style: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        return testlib.tiers_font_paths(TIERS_DIR, style)
    except Exception as error:
        raise RuntimeError(f"tiers_paths({style}) failed: {error}") from error


def main_paths(style):
    """Return the artefact paths of main's shipped v2.1 font of one style (the differential reference).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        return constants.font_paths(style)
    except Exception as error:
        raise RuntimeError(f"main_paths({style}) failed: {error}") from error


def style_prefix(style):
    """Return the Strict sentinel (or nothing) put before every expression of a generated line.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        return test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style])
    except Exception as error:
        raise RuntimeError(f"style_prefix({style}) failed: {error}") from error


def probes_dir():
    """Return the directory of the budget-override probes (env override, then the main checkout)."""
    try:
        for candidate in (os.environ.get(test_abort_engines.PROBE_DIR_ENV, ""), MAIN_PROBES):
            if candidate and os.path.isdir(candidate):
                return candidate
        raise RuntimeError("no abort probes found")
    except Exception as error:
        raise RuntimeError(f"probes_dir failed: {error}") from error


def write_json(name, payload):
    """Write one results file and return its path.

    Args:
        name: file name inside results/.
        payload: JSON-serialisable object.
    """
    try:
        path = os.path.join(ensure_dir(RESULTS), name)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=1, ensure_ascii=False)
        return path
    except Exception as error:
        raise RuntimeError(f"write_json({name}) failed: {error}") from error


# --------------------------------------------------------------------------------------------- operands


def digit_run(random_source, length, form):
    """Return an integer digit string of one length in one form.

    Args:
        random_source: random.Random.
        length: number of digits (>= 1).
        form: "random", "nines", "power" (1 then zeros), "leadzero" (zeros then a non-zero digit),
            "zeros" (all zeros) or "ones".
    """
    try:
        if form == "nines":
            return "9" * length
        if form == "power":
            return "1" + "0" * (length - 1)
        if form == "leadzero":
            return "0" * (length - 1) + random_source.choice("123456789")
        if form == "zeros":
            return "0" * length
        if form == "ones":
            return "1" * length
        first = random_source.choice("123456789") if length > 1 else random_source.choice(DIGITS)
        return first + "".join(random_source.choice(DIGITS) for _unused in range(length - 1))
    except Exception as error:
        raise RuntimeError(f"digit_run({length}, {form}) failed: {error}") from error


def operand_text(random_source, integer_length, fraction_length, form):
    """Return one operand: an integer part and an optional fraction part.

    Args:
        random_source: random.Random.
        integer_length: digits before the point.
        fraction_length: digits after the point (0: no point).
        form: digit form of the integer part (digit_run).
    """
    try:
        text = digit_run(random_source, integer_length, form)
        if fraction_length:
            fraction_form = "nines" if form == "nines" else ("zeros" if form == "power" else "random")
            fraction = digit_run(random_source, fraction_length, fraction_form)
            if fraction_form == "random":
                fraction = "".join(random_source.choice(DIGITS) for _unused in range(fraction_length))
            text += POINT + fraction
        return text
    except Exception as error:
        raise RuntimeError(f"operand_text failed: {error}") from error


def chain_text(operands, operators, signed):
    """Return `[-]a op b op c ... =`.

    Args:
        operands: operand strings.
        operators: operator characters (len(operands) - 1).
        signed: put a hyphen-minus sign before the first operand.
    """
    try:
        text = (HYPHEN if signed else "") + operands[0]
        for operator_char, operand in zip(operators, operands[1:]):
            text += operator_char + operand
        return text + EQUAL
    except Exception as error:
        raise RuntimeError(f"chain_text failed: {error}") from error


def with_prefix(body, prefix):
    """Return a single-expression line with the Strict sentinel (or, for a signed body in Regular, a space).

    Args:
        body: expression text.
        prefix: style prefix ("" in Regular).
    """
    try:
        if body.startswith(tuple(constants.LEADING_SIGN_CHARS)) and not prefix:
            return SPACE + body
        return prefix + body
    except Exception as error:
        raise RuntimeError(f"with_prefix failed: {error}") from error


# --------------------------------------------------------------------------------------------- corpora


def boundary_lines(random_source, prefix):
    """Systematic two-operand lines: integer lengths around W1 and W, fractions 0/1/8, five digit forms, signs.

    Args:
        random_source: random.Random.
        prefix: style prefix.
    """
    try:
        lengths = (1, 2, W1 - 2, W1 - 1, W1, W1 + 1, W1 + 2, W1 + 3, 2 * W1, W_FULL - 1, W_FULL, W_FULL + 1)
        forms = ("random", "nines", "power", "leadzero")
        fractions = (0, 1, F_DIGITS)
        lines = []
        for left_length in lengths:
            for right_length in lengths:
                for operator_char in ADDITIVE_OPERATORS:
                    for form in forms:
                        left_fraction = random_source.choice(fractions)
                        right_fraction = random_source.choice(fractions)
                        signed = random_source.random() < 0.3
                        left = operand_text(random_source, left_length, left_fraction, form)
                        right_form = random_source.choice(("random", "nines", "power", "ones", form))
                        right = operand_text(random_source, right_length, right_fraction, right_form)
                        lines.append(with_prefix(chain_text([left, right], [operator_char], signed), prefix))
        return lines
    except Exception as error:
        raise RuntimeError(f"boundary_lines failed: {error}") from error


def late_overflow_lines(random_source, prefix):
    """3- and 4-operand chains over every length pattern from {1, W1-1, W1, W1+1, W1+2}: the long operand in
    any position, in particular only the 3rd or 4th; random operators, signs, fractions and forms.

    Args:
        random_source: random.Random.
        prefix: style prefix.
    """
    try:
        lengths = (1, W1 - 1, W1, W1 + 1, W1 + 2)
        lines = []
        for operand_count in (3, 4):
            patterns = [[]]
            for _unused in range(operand_count):
                patterns = [pattern + [length] for pattern in patterns for length in lengths]
            for pattern in patterns:
                for _variant in range(2):
                    operands = [operand_text(random_source, length, random_source.choice((0, 0, 1, F_DIGITS)),
                                             random_source.choice(("random", "nines", "power", "leadzero")))
                                for length in pattern]
                    operators = [random_source.choice(CHAIN_OPERATORS) for _unused in range(operand_count - 1)]
                    signed = random_source.random() < 0.35
                    lines.append(with_prefix(chain_text(operands, operators, signed), prefix))
        return lines
    except Exception as error:
        raise RuntimeError(f"late_overflow_lines failed: {error}") from error


def split_value(random_source, total, parts):
    """Return `parts` non-negative integers that sum to `total` (random cut points).

    Args:
        random_source: random.Random.
        total: non-negative integer.
        parts: number of parts.
    """
    try:
        cuts = sorted(random_source.randint(0, total) for _unused in range(parts - 1))
        bounds = [0] + cuts + [total]
        return [bounds[index + 1] - bounds[index] for index in range(parts)]
    except Exception as error:
        raise RuntimeError(f"split_value failed: {error}") from error


def carry_lines(random_source, prefix):
    """Sums and differences whose carry or borrow crosses column W1+1 (the tier boundary): targets 10^20 +- d,
    chains of short operands summing to exactly 10^20, long operands with small results, fractions that carry
    into the integer part at the boundary, and the extreme four-operand sums.

    Args:
        random_source: random.Random.
        prefix: style prefix.
    """
    try:
        power = 10 ** W1
        nines = "9" * W1
        fixed = [
            f"{nines}+1=", f"1+{nines}=", f"{power}-1=", f"1-{power}=", f"-{nines}-1=", f"-1-{nines}=",
            f"{power}{MINUS_SIGN}{nines}=", f"{nines}{MINUS_SIGN}{power}=", f"-{power}+{power}=",
            f"{nines}.99999999+0.00000001=", f"0.00000001+{nines}.99999999=", f"{power}-0.00000001=",
            f"-{nines}.99999999-0.00000001=", f"{power}.00000000-{nines}.99999999=",
            f"{nines}+{nines}+{nines}+{nines}=", f"-{nines}{MINUS_SIGN}{nines}{MINUS_SIGN}{nines}{MINUS_SIGN}{nines}=",
            f"{nines}.99999999+{nines}.99999999+{nines}.99999999+{nines}.99999999=",
            f"{nines}+1-1=", f"{nines}+1{MINUS_SIGN}1=", f"{nines}+1{MINUS_SIGN}{power}=", f"1+{nines}{MINUS_SIGN}{nines}=",
            f"{power}+{power}{MINUS_SIGN}{power}{MINUS_SIGN}{power}=", f"5{'0' * (W1 - 1)}+5{'0' * (W1 - 1)}=",
            f"25{'0' * (W1 - 2)}+25{'0' * (W1 - 2)}+25{'0' * (W1 - 2)}+25{'0' * (W1 - 2)}=",
            f"{'9' * (W1 + 1)}+1=", f"{'1' + '0' * W1}-1=", f"1{'0' * (W1 + 1)}{MINUS_SIGN}1=",
            f"{'9' * W_FULL}+1=", f"{'9' * W_FULL}+0=", f"-{'9' * W_FULL}-1=", f"{'9' * (W_FULL - 1)}+1=",
            f"{'9' * W_FULL}.99999999+0.00000001=",
            f"0{nines}+1=", f"00{nines}+1=", f"{'0' * W1}1+{'0' * W1}1=", f"{'0' * (W_FULL - 1)}1+1=",
            f"{'0' * W_FULL}1+1=", f"1+{'0' * W_FULL}1=", f"{'0' * W1}.5+0.5=", f"-{'0' * W1}1+1=",
        ]
        lines = [with_prefix(body, prefix) for body in fixed]
        for _unused in range(1500):
            exponent = random_source.choice((W1 - 1, W1, W1, W1 + 1))
            target = 10 ** exponent + random_source.randint(-3, 3) * random_source.choice((1, 10, 10 ** 8))
            parts = random_source.randint(2, 4)
            values = split_value(random_source, max(target, 0), parts)
            operators = []
            texts = []
            for index, value in enumerate(values):
                if index and random_source.random() < 0.3:
                    # Move a part to the other side: + x becomes - (-x) is not allowed; use a borrow form instead.
                    operators.append(MINUS_SIGN)
                    texts.append(str(value))
                else:
                    if index:
                        operators.append(PLUS)
                    texts.append(str(value))
            if random_source.random() < 0.3:
                texts = [text[:-F_DIGITS] + POINT + text[-F_DIGITS:] if len(text) > F_DIGITS else "0." + text.zfill(F_DIGITS)
                         for text in texts]
            signed = random_source.random() < 0.2
            lines.append(with_prefix(chain_text(texts, operators, signed), prefix))
        return lines
    except Exception as error:
        raise RuntimeError(f"carry_lines failed: {error}") from error


def packed_lines(random_source, prefix):
    """Lines of many sums: short only, long only, and mixtures, with several separators.

    Args:
        random_source: random.Random.
        prefix: style prefix.
    """
    try:
        units = {
            "short": "1+1=", "pair": "12+30=", "chain": "1.5+2-0.25=", "w1": "9" * W1 + "+1=",
            "long": "1" + "0" * W1 + "+1=", "longtail": "1+2+3+" + "4" * (W1 + 1) + "=",
            "signed": "-" + "5" * (W1 + 1) + "+1=", "overflow": "9" * (W_FULL + 1) + "+1=",
            "mul": "12" + TIMES + "9=", "div": "17/5=", "decdiv": "22/7=",
        }
        separators = (SPACE, SPACE + SPACE, " x ", ", ", " = ", NBSP + SPACE)
        lines = []
        for count in (2, 3, 5, 10, 25, 50, 100):
            for key, unit in units.items():
                separator = random_source.choice(separators)
                lines.append(separator.join(prefix + unit if not unit.startswith(HYPHEN) or prefix
                                            else SPACE + unit for _unused in range(count)))
            for _variant in range(6):
                keys = [random_source.choice(list(units)) for _unused in range(count)]
                pieces = []
                for key in keys:
                    unit = units[key]
                    pieces.append(prefix + unit if not unit.startswith(HYPHEN) or prefix else SPACE + unit)
                lines.append(random_source.choice(separators).join(pieces))
        # Neighbours right next to each other with the smallest legal separator, short <-> long both ways.
        long_unit = "1" + "0" * W1 + "+1="
        for left in ("1+1=", long_unit, "-1+" + "2" * (W1 + 1) + "=", "7+8+9+" + "1" * (W1 + 2) + "="):
            for right in ("1+1=", long_unit, "1+" + "9" * W1 + "=", "2" + "0" * W1 + "-1="):
                for separator in (SPACE, "a", ";", "\t"):
                    lines.append(prefix + left + separator + prefix + right)
        return lines
    except Exception as error:
        raise RuntimeError(f"packed_lines failed: {error}") from error


def insert_at(text, position, piece):
    """Return text with piece inserted before index position.

    Args:
        text: string.
        position: insertion index.
        piece: inserted string.
    """
    try:
        return text[:position] + piece + text[position:]
    except Exception as error:
        raise RuntimeError(f"insert_at failed: {error}") from error


def interaction_lines(random_source, prefix):
    """x, / and ss02 neighbours; user marks, joiners, variation selectors and other ignorables inside long
    operands (at the tier column and elsewhere); right-to-left contexts; NBSP / ZWSP inside a long operand.

    Args:
        random_source: random.Random.
        prefix: style prefix.
    """
    try:
        lines = []
        long_a = "1" + "2" * W1 + "3"
        exprs = [f"{long_a}+1=", f"1+{long_a}=", f"{'9' * W1}+1=", f"1+2+3+{long_a}=", f"{long_a}.5-0.75="]
        neighbours = [f"12{TIMES}9=", f"512*512=", f"17/5=", f"22/7=", f"7{DIVIDE}0=", f"{'9' * 20}{TIMES}{'9' * 20}=",
                      f"{'9' * 20}/7=", "1/7=", "-3+5=", "1+1="]
        for expression in exprs:
            for neighbour in neighbours:
                lines.append(prefix + expression + SPACE + prefix + neighbour)
                lines.append(prefix + neighbour + SPACE + prefix + expression)
        inserts = (COMBINING_ACUTE, COMBINING_DIAERESIS, COMBINING_KEYCAP, COMBINING_MACRON, ZWJ, ZWNJ, WORD_JOINER,
                   SOFT_HYPHEN, CGJ, VS15, VS16, LRM, RLM, ZWSP, NBSP, "\u202f", "\u2009", "\ufeff", "\u061c")
        for expression in exprs[:3] + [f"{'9' * W1}+{'9' * W1}=", f"{'1' * (W1 - 1)}+{'1' * 3}="]:
            digit_positions = [index for index, character in enumerate(expression) if character in DIGITS]
            # Positions around the tier column of the first operand and of the last one, and the operator.
            first_operand_end = next(index for index, character in enumerate(expression) if character in "+-.")
            spots = sorted({1, first_operand_end - W1, first_operand_end - W1 + 1, first_operand_end - 1,
                            first_operand_end, first_operand_end + 1, len(expression) - 2, len(expression) - 1}
                           | set(random_source.sample(digit_positions, min(4, len(digit_positions)))))
            for piece in inserts:
                for spot in spots:
                    if 0 < spot < len(expression):
                        lines.append(prefix + insert_at(expression, spot, piece))
        for expression in exprs:
            lines += [ARABIC_WORD + SPACE + prefix + expression, prefix + expression + SPACE + ARABIC_WORD,
                      HEBREW_WORD + SPACE + prefix + expression + SPACE + HEBREW_WORD,
                      RLM + prefix + expression, prefix + expression + RLM, "\u202b" + prefix + expression + "\u202c",
                      "\u2067" + prefix + expression + "\u2069", ARABIC_INDIC_ONE + expression,
                      prefix + expression.replace("1", ARABIC_INDIC_ONE, 1)]
        return lines
    except Exception as error:
        raise RuntimeError(f"interaction_lines failed: {error}") from error


def ss02_lines(prefix):
    """Lines with division and tiered sums for the remainder form (ss02).

    Args:
        prefix: style prefix.
    """
    try:
        long_a = "1" + "0" * W1
        bodies = [f"22/7= {long_a}+1= 17/5=", f"{long_a}{MINUS_SIGN}1= 22/7=", f"17/5= 1+1= {'9' * W1}+1=",
                  f"{'9' * 20}/7= {'9' * (W1 + 1)}+1=", f"1/7= -{'5' * (W1 + 1)}+1= 10/3=",
                  f"{'9' * W1}+1= {'9' * 20}{DIVIDE}7= 12{TIMES}9= 7/8=", f"22/7={'9' * W1}+1="]
        return [" ".join(prefix + part if part else part for part in body.split(" ")) for body in bodies]
    except Exception as error:
        raise RuntimeError(f"ss02_lines failed: {error}") from error


def misread_lines(random_source, prefix):
    """Text that is not an expression (or is one only in part) with long digit runs: IDs, phone and card
    numbers, dates, long numbers glued to letters, too many fraction digits, two points, look-alikes.

    Args:
        random_source: random.Random.
        prefix: style prefix (Strict: added in front of some lines so a start marker exists).
    """
    try:
        long_a = "1" * (W1 + 1)
        bodies = [
            f"ID{long_a}+1=", f"x{long_a}+1=", f"{long_a}x+1=", f"{long_a}+1x=", f"{long_a}+1=x", f"{long_a}+1==",
            f"{long_a}+=1", f"+{long_a}+1=", f"{long_a}++1=", f"{long_a}..5+1=", f"{long_a}.5.5+1=",
            f"{long_a}.123456789+1=", f"1+{long_a}.123456789=", f"{long_a},5+1=", f"{long_a} +1=", f"{long_a}+ 1=",
            f"{long_a}+1 =", f"2024-12-23-{long_a}=", f"{long_a}-2-3=", f"+44-20-{long_a}=", f"4111 1111 1111 1111 {long_a}+1=",
            f"{long_a}e5+1=", f"0x{long_a}+1=", f"{long_a}%+1=", f"${long_a}+1=", f"{long_a}+1=2", f"{long_a}+1=3 ok",
            f"{long_a}+1={long_a}", f"{long_a}\u2260{long_a}=", f"{long_a}+1\u2248", f"O{'0' * W1}+1=", f"l{'1' * W1}+1=",
            f"{'1' * W1}O+1=", f"{'1' * W1}l+1=", f"S{'5' * W1}+1=", f"{long_a}/{long_a}/{long_a}=",
            f"{long_a}:{long_a}=", f"{long_a}={long_a}+1", f"={long_a}+1", f"{long_a}+1+2+3+4=", f"1+2+3+4+{long_a}=",
            f"-{long_a}-{long_a}-{long_a}-{long_a}-{long_a}=", f"--{long_a}+1=", f"\u2212\u2212{long_a}+1=",
            f"{long_a}.+1=", f"{long_a}+.5=", f".{long_a}+1=", f"{long_a}+1.=", f"\uff11{long_a}+1=",
            f"{long_a}\u00b2+1=", f"\u00b9{long_a}+1=", f"{long_a}+\u00bd=", f"1\u2009{long_a}+1=",
            f"{'1' * (W_FULL + 5)}+1=", f"{'1' * W1}-{'1' * W1}-{'1' * W1}=",
        ]
        lines = []
        for body in bodies:
            lines.append(body)
            lines.append(prefix + body if prefix else SPACE + body)
        return lines
    except Exception as error:
        raise RuntimeError(f"misread_lines failed: {error}") from error


def random_lines(random_source, prefix, count):
    """Fuzz: random chains (1 to 5 operands) whose integer lengths cluster around W1, with fractions of 0..9
    digits, signs, all three operators and the occasional stray character.

    Args:
        random_source: random.Random.
        prefix: style prefix.
        count: number of lines.
    """
    try:
        strays = ("", "", "", "", "", " ", "x", ".", "-", "=", NBSP, "0")
        length_pool = [1, 2, 3, 8, 12, 17, 18, 19, 19, 20, 20, 20, 21, 21, 21, 22, 23, 25, 30, 41, 80, 159, 160, 161]
        lines = []
        for _unused in range(count):
            operand_count = random_source.choice((1, 2, 2, 3, 3, 4, 4, 5))
            operands = [operand_text(random_source, random_source.choice(length_pool),
                                     random_source.choice((0, 0, 0, 1, 2, 7, 8, 9)),
                                     random_source.choice(("random", "random", "nines", "power", "leadzero", "zeros")))
                        for _unused in range(operand_count)]
            operators = [random_source.choice(ADDITIVE_OPERATORS) for _unused in range(operand_count - 1)]
            body = chain_text(operands, operators, random_source.random() < 0.3)
            if body.startswith(HYPHEN) and random_source.random() < 0.4:
                body = MINUS_SIGN + body[1:]
            stray = random_source.choice(strays)
            if stray:
                body = insert_at(body, random_source.randint(0, len(body)), stray)
            lines.append(with_prefix(body, prefix))
        return lines
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


def oracle_corpus(style, random_count, seed):
    """Return {group: [lines]} for one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        random_count: fuzz lines.
        seed: random seed.
    """
    try:
        random_source = random.Random(seed)
        prefix = style_prefix(style)
        return {
            GROUP_BOUNDARY: boundary_lines(random_source, prefix),
            GROUP_LATE: late_overflow_lines(random_source, prefix),
            GROUP_CARRY: carry_lines(random_source, prefix),
            GROUP_PACKED: packed_lines(random_source, prefix),
            GROUP_INTERACT: interaction_lines(random_source, prefix),
            GROUP_MISREAD: misread_lines(random_source, prefix),
            GROUP_RANDOM: random_lines(random_source, prefix, random_count),
            GROUP_SS02: ss02_lines(prefix),
        }
    except Exception as error:
        raise RuntimeError(f"oracle_corpus({style}) failed: {error}") from error


# --------------------------------------------------------------------------------------------- oracle check

WORKER_STATE = {}


def worker_state(style):
    """Return (and cache per process) the shapers, display maps and oracles of the tiers and main fonts.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        if style not in WORKER_STATE:
            tiers, main = tiers_paths(style), main_paths(style)
            widths, tiers_map = testlib.load_display_map(tiers["display_map"])
            _main_widths, main_map = testlib.load_display_map(main["display_map"])
            oracle = testlib.build_oracle_pattern(widths, test_harfbuzz.STYLE_BOUNDARY[style])
            WORKER_STATE[style] = {
                "tiers": testlib.HarfBuzzShaper(tiers["ttf"]), "main": testlib.HarfBuzzShaper(main["ttf"]),
                "tiers_map": tiers_map, "main_map": main_map, "oracle": oracle,
                "oracle_ss02": test_abort_safety.remainder_form_oracle(oracle),
            }
        return WORKER_STATE[style]
    except Exception as error:
        raise RuntimeError(f"worker_state({style}) failed: {error}") from error


def render_line(shaper, display_map, text, features):
    """Return (visible text, aborted flag) of one shaping.

    Args:
        shaper: testlib.HarfBuzzShaper.
        display_map: its display map.
        text: input line.
        features: feature dict or None.
    """
    try:
        names, clusters, succeeded = shaper.shape_full(text, features)
        decoded = testlib.decode_glyphs(names, clusters, text, display_map)
        return test_abort_safety.visible_text(decoded, False), not succeeded
    except Exception as error:
        raise RuntimeError(f"render_line failed: {error}") from error


def oracle_chunk(task):
    """Worker: shape a chunk of lines with the tiers and main fonts; compare with the oracle.

    Args:
        task: (style, group, lines, ss02 flag).
    """
    try:
        style, group, lines, use_ss02 = task
        state = worker_state(style)
        oracle = state["oracle_ss02"] if use_ss02 else state["oracle"]
        features = FEATURES_SS02 if use_ss02 else None
        result = {"style": style, "group": group, "cases": 0, "pass": 0, "aborts": 0, "main_differs": 0,
                  "outcomes": dict.fromkeys(OUTCOMES, 0), "failures": [], "diffs": [], "computed": 0}
        for text in lines:
            expected = oracle.render(text)
            tiers_seen, tiers_aborted = render_line(state["tiers"], state["tiers_map"], text, features)
            main_seen, _main_aborted = render_line(state["main"], state["main_map"], text, features)
            result["cases"] += 1
            result["aborts"] += int(tiers_aborted)
            result["computed"] += int(expected != text)
            outcome = test_abort_safety.classify(tiers_seen, text, oracle)
            result["outcomes"][outcome] += 1
            if tiers_seen == expected and not tiers_aborted:
                result["pass"] += 1
            elif len(result["failures"]) < FAILURES_KEPT:
                result["failures"].append({"input": text, "tiers": tiers_seen, "expected": expected,
                                           "main": main_seen, "outcome": outcome, "aborted": tiers_aborted})
            if tiers_seen != main_seen:
                result["main_differs"] += 1
                if len(result["diffs"]) < FAILURES_KEPT:
                    result["diffs"].append({"input": text, "tiers": tiers_seen, "main": main_seen,
                                            "expected": expected})
        return result
    except Exception as error:
        raise RuntimeError(f"oracle_chunk failed: {error}") from error


def merge_results(results):
    """Merge chunk results into {style: {group: totals}}.

    Args:
        results: list of oracle_chunk results.
    """
    try:
        merged = {}
        for chunk in results:
            entry = merged.setdefault(chunk["style"], {}).setdefault(chunk["group"], {
                "cases": 0, "pass": 0, "aborts": 0, "main_differs": 0, "computed": 0,
                "outcomes": dict.fromkeys(OUTCOMES, 0), "failures": [], "diffs": []})
            for key in ("cases", "pass", "aborts", "main_differs", "computed"):
                entry[key] += chunk[key]
            for outcome, count in chunk["outcomes"].items():
                entry["outcomes"][outcome] += count
            entry["failures"] = (entry["failures"] + chunk["failures"])[:FAILURES_KEPT]
            entry["diffs"] = (entry["diffs"] + chunk["diffs"])[:FAILURES_KEPT]
        return merged
    except Exception as error:
        raise RuntimeError(f"merge_results failed: {error}") from error


def check_oracle(arguments):
    """uharfbuzz: tiers font vs oracle and vs main on the RT6 corpus.

    Args:
        arguments: parsed arguments (styles, jobs, count, seed).
    """
    try:
        tasks = []
        for style in arguments.styles.split(","):
            corpus = oracle_corpus(style, arguments.count, arguments.seed)
            for group, lines in corpus.items():
                for start in range(0, len(lines), CHUNK_LINES):
                    chunk = lines[start:start + CHUNK_LINES]
                    tasks.append((style, group, chunk, False))
                    if group == GROUP_SS02 or (group == GROUP_INTERACT and start == 0):
                        tasks.append((style, group + "+ss02", chunk, True))
        started = time.time()
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            results = list(pool.map(oracle_chunk, tasks))
        merged = merge_results(results)
        for style, groups in merged.items():
            for group, entry in groups.items():
                print(f"[{style:7s} {group:14s}] {entry['pass']:6d}/{entry['cases']:6d} pass, computed "
                      f"{entry['computed']}, aborts {entry['aborts']}, differs from main {entry['main_differs']}, "
                      + " ".join(f"{key} {value}" for key, value in entry["outcomes"].items()))
                for failure in entry["failures"][:4]:
                    print(f"    FAIL {failure['outcome']} {failure['input'][:90]!r}\n         tiers "
                          f"{failure['tiers'][-90:]!r}\n      expected {failure['expected'][-90:]!r}\n          main "
                          f"{failure['main'][-90:]!r}")
                for diff in entry["diffs"][:3]:
                    print(f"    DIFF {diff['input'][:90]!r}: tiers {diff['tiers'][-60:]!r} main {diff['main'][-60:]!r}")
        print(f"elapsed {time.time() - started:.0f} s")
        print("report ->", write_json("oracle.json", merged))
        return merged
    except Exception as error:
        raise RuntimeError(f"check_oracle failed: {error}") from error


# --------------------------------------------------------------------------------------------- Decimal check

SINGLE_CHAIN_PATTERN = re.compile(r"^[ =]?(?P<sign>[-\u2212]?)(?P<first>\d+(?:\.\d+)?)"
                                  r"(?P<rest>(?:[-+\u2212]\d+(?:\.\d+)?)*)=$")
DECIMAL_PRECISION = 1000
TERM_PATTERN = re.compile(r"([-+\u2212])(\d+(?:\.\d+)?)")


def decimal_result(text):
    """Return the result a single-chain line must show, computed with Python's Decimal (not the oracle), or
    None if the line is not a plain single chain.

    The display rules: as many fraction digits as the longest operand fraction, no leading zeros, a '-' only
    for a non-zero negative value.

    Args:
        text: input line.
    """
    try:
        from decimal import Decimal, localcontext

        match = SINGLE_CHAIN_PATTERN.match(text)
        if not match:
            return None
        terms = [(match["sign"] and HYPHEN or PLUS, match["first"])] + TERM_PATTERN.findall(match["rest"])
        with localcontext() as context:
            context.prec = DECIMAL_PRECISION
            total = Decimal(0)
            fraction_digits = 0
            for operator_char, operand in terms:
                value = Decimal(operand)
                total += -value if operator_char in (HYPHEN, MINUS_SIGN) else value
                fraction_digits = max(fraction_digits, len(operand.split(POINT)[1]) if POINT in operand else 0)
            shown = f"{abs(total):.{fraction_digits}f}"
            return (HYPHEN if total < 0 else "") + shown
    except Exception as error:
        raise RuntimeError(f"decimal_result({text[:40]!r}) failed: {error}") from error


def check_decimal(arguments):
    """Check the oracle's results for the single-chain lines of the corpus against Decimal arithmetic.

    The tiers font equals the oracle on every corpus line (check `oracle`), so this makes the arithmetic claim
    independent of the oracle.

    Args:
        arguments: parsed arguments (styles, count, seed).
    """
    try:
        report = {}
        for style in arguments.styles.split(","):
            widths, _display_map = testlib.load_display_map(tiers_paths(style)["display_map"])
            oracle = testlib.build_oracle_pattern(widths, test_harfbuzz.STYLE_BOUNDARY[style])
            corpus = oracle_corpus(style, arguments.count, arguments.seed)
            checked, disagree, examples = 0, 0, []
            for group in (GROUP_BOUNDARY, GROUP_LATE, GROUP_CARRY, GROUP_RANDOM):
                for text in corpus[group]:
                    rendered = oracle.render(text)
                    if rendered == text or not rendered.startswith(text):
                        continue
                    wanted = decimal_result(text.strip(SPACE))
                    if wanted is None:
                        continue
                    checked += 1
                    if rendered[len(text):] != wanted:
                        disagree += 1
                        if len(examples) < 20:
                            examples.append({"input": text, "oracle": rendered[len(text):], "decimal": wanted})
            report[style] = {"checked": checked, "disagree": disagree, "examples": examples}
            print(f"[decimal {style}] {checked} computed single chains checked against Decimal, {disagree} disagree")
            for example in examples[:8]:
                print("    ", example)
        print("report ->", write_json("decimal.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_decimal failed: {error}") from error


# --------------------------------------------------------------------------------------------- abort sweep


def sweep_bodies():
    """Return the bodies of the tiers abort corpus (the Strict sentinel is added per style)."""
    try:
        nines = "9" * W1
        power = "1" + "0" * W1
        long_a = "12345678901234567890" + "1"
        return [
            f"{nines}+1=", f"{power}-1=", f"1-{power}=", f"-{nines}-1=", f"1+2+3+{power}=",
            f"5+6+{long_a}.5=", f"{nines}.12345678+0.87654322=",
            f"25{'0' * (W1 - 2)}+25{'0' * (W1 - 2)}+25{'0' * (W1 - 2)}+25{'0' * (W1 - 2)}=",
            f"-{long_a}{MINUS_SIGN}1.5+2=", f"{'0' * W1}1+1=",
            f"1+1= {long_a}+1= 2+2=", f"{long_a}+1= 7+8= {nines}+1=",
            f"12{TIMES}9= {power}+5= 17/5= -3+5=", f"22/7= {power}{MINUS_SIGN}1= 17/5=",
            f"{'1' * (W_FULL + 1)}+1= 1+1=", f"{'7' * 40}+{'8' * 40}=", f"1+{'3' * 39}.25-{'2' * 41}=",
        ]
    except Exception as error:
        raise RuntimeError(f"sweep_bodies failed: {error}") from error


def sweep_lines_for(style):
    """Return the sweep lines of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = style_prefix(style)
        lines = []
        for body in sweep_bodies():
            parts = body.split(SPACE)
            lines.append(SPACE.join(with_prefix(part, prefix) if part.endswith(EQUAL) else part for part in parts))
        return lines
    except Exception as error:
        raise RuntimeError(f"sweep_lines_for({style}) failed: {error}") from error


def dense_plan(costs, lookup_names, samples, full):
    """Like test_abort_engines.plan_budgets but every budget inside the tier lookups, SEAL and REVEAL.

    Args:
        costs: [c_0 .. c_n].
        lookup_names: the n lookup names.
        samples: budgets per sampled lookup.
        full: every budget everywhere.
    """
    try:
        plan = []
        intervals = [(test_abort_engines.LOOKUP_BEFORE_PIPELINE, 0, costs[0])]
        intervals += [(lookup_names[index], costs[index], costs[index + 1]) for index in range(len(lookup_names))]
        for name, start, stop in intervals:
            if stop <= start:
                continue
            if full or name in DENSE_LOOKUPS or stop - start <= samples:
                budgets = range(start, stop)
            else:
                step = (stop - 1 - start) / (samples - 1)
                budgets = sorted({start + round(step * index) for index in range(samples)})
            plan.extend((budget, name) for budget in budgets)
        return plan
    except Exception as error:
        raise RuntimeError(f"dense_plan failed: {error}") from error


def sweep_task(task):
    """Worker: sweep the tiers corpus of one (version, style, features) with test_abort_engines.sweep_font.

    Args:
        task: dict for test_abort_engines.sweep_font plus "lines" and "work".
    """
    try:
        lines = task["lines"]
        test_abort_engines.WORK_DIR = task["work"]
        test_abort_engines.corpus = lambda _max_digits, _boundary, _tier1=None: list(lines)
        test_abort_engines.plan_budgets = dense_plan
        summary = test_abort_engines.sweep_font(task)
        summary["tier_lookup_hits"] = {name: summary["lookup_hits"].get(name, 0) for name in TIER_LOOKUPS}
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_task({task.get('version')}, {task.get('label')}) failed: {error}") from error


def check_sweep(arguments):
    """Per-op abort sweep of the tiers corpus on the real engines, Regular and Strict, plain and ss02.

    Args:
        arguments: parsed arguments (versions, styles, samples, full, jobs).
    """
    try:
        os.environ[test_abort_engines.PROBE_DIR_ENV] = probes_dir()
        work = ensure_dir(os.path.join(SCRATCH, "abort"))
        test_abort_engines.WORK_DIR = work
        tasks = []
        for style in arguments.styles.split(","):
            paths = tiers_paths(style)
            label = f"tiers-{style}"
            prefix_fonts = test_abort_engines.truncated_fonts(paths["ttf"], label, False, paths["display_map"])
            lines = sweep_lines_for(style)
            division_lines = [text for text in lines if test_harfbuzz.is_division_line(text)]
            for version in arguments.versions.split(","):
                probe = test_abort_engines.find_probe(version)
                if probe is None:
                    raise RuntimeError(f"no probe for {version}")
                for features, feature_lines in (("", lines), (SS02, division_lines)):
                    tasks.append({"version": version, "probe": probe, "label": label, "font": paths["ttf"],
                                  "display": paths["display_map"], "boundary": test_harfbuzz.STYLE_BOUNDARY[style],
                                  "samples": arguments.samples, "full": arguments.full, "prefix_fonts": prefix_fonts,
                                  "control": False, "features": features, "lines": feature_lines, "work": work})
        started = time.time()
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            summaries = list(pool.map(sweep_task, tasks))
        for summary in summaries:
            totals = summary["totals"]
            print(f"[{summary['version']:>6} {summary['font']:>20}] {sum(totals.values()):7d} cuts: "
                  + " ".join(f"{key} {value}" for key, value in totals.items())
                  + "  tier hits " + " ".join(f"{key} {value}" for key, value in summary["tier_lookup_hits"].items()))
            for problem in summary["problems"][:10]:
                print("    PROBLEM", problem)
            for line in summary["lines"]:
                for example in line["examples"]:
                    if example["outcome"] == OUTCOME_WRONG:
                        print("    WRONG", line["text"][:60], example)
        print(f"elapsed {time.time() - started:.0f} s")
        out = write_json(f"sweep-{'full' if arguments.full else 'dense'}.json", summaries)
        print("report ->", out)
        return summaries
    except Exception as error:
        raise RuntimeError(f"check_sweep failed: {error}") from error


# --------------------------------------------------------------------------------------------- lencap


def probe_cases(probe, font_path, cases, features="", fresh=False):
    """Run a probe on (text, max_ops or None, max_len or None) cases; return [(ok, names, clusters)].

    Args:
        probe: probe binary path.
        font_path: TTF path.
        cases: list of (text, max_ops, max_len); None keeps the engine's default.
        features: comma-separated feature list.
        fresh: give every case a new buffer (RT4_FRESH).
    """
    try:
        work = ensure_dir(os.path.join(SCRATCH, "cases"))
        path = os.path.join(work, f"cases-{os.getpid()}-{time.time_ns()}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            for text, max_ops, max_len in cases:
                head = (f"!{max_ops} " if max_ops is not None else "") + (f"~{max_len} " if max_len is not None else "")
                handle.write(head + " ".join(f"{ord(character):x}" for character in text) + "\n")
        environment = dict(os.environ, **({"RT4_FRESH": "1"} if fresh else {}))
        command = [probe, font_path, path] + ([features] if features else [])
        completed = subprocess.run(command, capture_output=True, text=True, check=True, env=environment)
        os.unlink(path)
        results = []
        for line in completed.stdout.splitlines():
            if line.startswith(test_abort_engines.VERSION_LINE_PREFIX):
                continue
            fields = line.split("\t", 4)
            names, clusters = [], []
            if len(fields) > 4 and fields[4]:
                for item in fields[4].split("|"):
                    name, cluster = item.rsplit("=", 1)
                    names.append(name)
                    clusters.append(int(cluster))
            results.append((fields[0] == "1", names, clusters))
        if len(results) != len(cases):
            raise RuntimeError(f"expected {len(cases)} results, got {len(results)}")
        return results
    except Exception as error:
        raise RuntimeError(f"probe_cases({os.path.basename(probe)}) failed: {error}") from error


def lencap_lines(prefix):
    """Return (sweep lines, packed lines): lines whose max_len is swept, and packed lines shaped with defaults.

    Args:
        prefix: style prefix.
    """
    try:
        long_unit = prefix + "1" + "0" * W1 + "+1="
        short_unit = prefix + "1+1="
        mixed = SPACE.join([short_unit, long_unit, prefix + "12" + TIMES + "9=", prefix + "22/7=",
                            prefix + "9" * W1 + "+1="])
        sweep = [long_unit, prefix + "1+2+3+" + "4" * (W1 + 1) + "=", mixed,
                 prefix + "9" * W1 + ".99999999+0.00000001="]
        packed = []
        for count in (10, 50, 100, 200, 400, 800):
            packed.append(SPACE.join([short_unit] * count))
            packed.append(SPACE.join([long_unit] * count))
            packed.append(SPACE.join([short_unit, long_unit] * (count // 2)))
            packed.append(SPACE.join([prefix + "1+1+1+1="] * count))
            packed.append(SPACE.join([mixed] * max(1, count // 5)))
        return sweep, packed
    except Exception as error:
        raise RuntimeError(f"lencap_lines failed: {error}") from error


def check_lencap(arguments):
    """Output cap sweep (max_len from the input length up) and default-budget packed lines on every engine.

    Args:
        arguments: parsed arguments (styles).
    """
    try:
        directory = probes_dir()
        report = {}
        for style in arguments.styles.split(","):
            paths = tiers_paths(style)
            judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"], test_harfbuzz.STYLE_BOUNDARY[style])
            sweep, packed = lencap_lines(style_prefix(style))
            for version in ALL_VERSIONS:
                probe = os.path.join(directory, test_abort_engines.PROBE_PREFIX + version)
                counts = dict.fromkeys(OUTCOMES, 0)
                expand_cut = dict.fromkeys(OUTCOMES, 0)
                examples = []
                for text in sweep:
                    needed = len(probe_cases(probe, paths["ttf"], [(text, None, None)])[0][1])
                    caps = sorted(set(range(len(text), needed + 2, max(1, (needed - len(text)) // 300))) | {needed - 1, needed})
                    shaped = probe_cases(probe, paths["ttf"], [(text, None, cap) for cap in caps], fresh=True)
                    for cap, (_ok, names, clusters) in zip(caps, shaped):
                        outcome, seen, _agree = judge.judge(names, clusters, text)
                        counts[outcome] += 1
                        # The cap stopped the shaping inside EXPAND: its output was dropped, so ovf1 survives.
                        if any(test_abort_engines.internal_name(name) == OVERFLOW_SHORT for name in names):
                            expand_cut[outcome] += 1
                        if outcome in (OUTCOME_WRONG, OUTCOME_PENDING) and len(examples) < 6:
                            examples.append({"cap": cap, "outcome": outcome, "seen": seen[-120:]})
                packed_counts = dict.fromkeys(OUTCOMES, 0)
                packed_examples = []
                shaped = probe_cases(probe, paths["ttf"], [(text, None, None) for text in packed])
                for text, (ok, names, clusters) in zip(packed, shaped):
                    outcome, seen, _agree = judge.judge(names, clusters, text)
                    packed_counts[outcome] += 1
                    if outcome != OUTCOME_CORRECT and len(packed_examples) < 6:
                        packed_examples.append({"length": len(text), "ok": ok, "outcome": outcome,
                                                "glyphs": len(names), "seen": seen[-80:]})
                report[f"{version} {style}"] = {"maxlen_sweep": counts, "cut_inside_expand": expand_cut,
                                                "maxlen_examples": examples,
                                                "packed": packed_counts, "packed_examples": packed_examples}
                print(f"[{version:>6} {style:7s}] max_len sweep " + " ".join(f"{key} {value}" for key, value in counts.items())
                      + " | of which cut inside EXPAND (ovf1 left) "
                      + " ".join(f"{key} {value}" for key, value in expand_cut.items())
                      + " | packed default " + " ".join(f"{key} {value}" for key, value in packed_counts.items()))
                for example in examples + packed_examples:
                    print("    ", example)
        print("report ->", write_json("lencap.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_lencap failed: {error}") from error


def check_expandcaps(arguments):
    """Count how many max_len values of the lencap sweep fall inside EXPAND's growth: between the buffer length
    after the lookups before EXPAND and after EXPAND (truncated fonts of the sweep's work directory).

    Args:
        arguments: parsed arguments (styles). Needs the truncated fonts written by `sweep`.
    """
    try:
        report = {}
        for style in arguments.styles.split(","):
            paths = tiers_paths(style)
            names = test_abort_engines.rlig_lookup_names(False, paths["display_map"])
            index = names.index(LOOKUP_EXPAND)
            work = os.path.join(SCRATCH, "abort", f"tiers-{style}")
            before = testlib.HarfBuzzShaper(os.path.join(work, f"first-{index:02d}.ttf"))
            after = testlib.HarfBuzzShaper(os.path.join(work, f"first-{index + 1:02d}.ttf"))
            full = testlib.HarfBuzzShaper(paths["ttf"])
            sweep, _packed = lencap_lines(style_prefix(style))
            rows = []
            for text in sweep:
                low, high = len(before.shape(text)[0]), len(after.shape(text)[0])
                needed = len(full.shape(text)[0])
                caps = sorted(set(range(len(text), needed + 2, max(1, (needed - len(text)) // 300))) | {needed - 1, needed})
                inside = sum(1 for cap in caps if low <= cap < high)
                rows.append({"input": text, "before_expand": low, "after_expand": high, "final": needed,
                             "caps": len(caps), "caps_inside_expand": inside})
                print(f"[expandcaps {style}] {text[:40]!r}: glyphs before EXPAND {low}, after {high}, final {needed}; "
                      f"{inside} of {len(caps)} caps inside EXPAND")
            report[style] = rows
        print("report ->", write_json("expandcaps.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_expandcaps failed: {error}") from error


def check_cgj(arguments):
    """HarfBuzz 2.6.4 and CGJ (U+034F): for every interact line holding a CGJ, is the 2.6.4 output, with the CGJ
    removed, the oracle's correct rendering of the line without the CGJ (i.e. correct-looking)?

    Args:
        arguments: parsed arguments (styles, seed).
    """
    try:
        probe = os.path.join(probes_dir(), test_abort_engines.PROBE_PREFIX + "2.6.4")
        report = {}
        for style in arguments.styles.split(","):
            lines = [text for text in oracle_corpus(style, 10, arguments.seed + 2)[GROUP_INTERACT] if CGJ in text]
            paths = tiers_paths(style)
            judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"], test_harfbuzz.STYLE_BOUNDARY[style])
            shaped = probe_cases(probe, paths["ttf"], [(text, None, None) for text in lines])
            tally = {}
            examples = []
            for text, (_ok, names, clusters) in zip(lines, shaped):
                outcome, seen, _agree = judge.judge(names, clusters, text)
                looks_right = seen.replace(CGJ, "") == judge.oracle.render(text.replace(CGJ, ""))
                key = f"{outcome} / correct-looking {looks_right}"
                tally[key] = tally.get(key, 0) + 1
                if len(examples) < 5:
                    examples.append({"input": text, "seen": seen})
            report[style] = {"lines": len(lines), "tally": tally, "examples": examples}
            print(f"[cgj 2.6.4 {style}] {len(lines)} lines: {tally}")
        print("report ->", write_json("cgj.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_cgj failed: {error}") from error


# --------------------------------------------------------------------------------------------- engines


def engines_task(task):
    """Worker: shape a corpus with one probe at the engine's DEFAULT budgets, tiers and main; judge both.

    Args:
        task: (version, style, {group: lines}).
    """
    try:
        version, style, corpus = task
        probe = os.path.join(probes_dir(), test_abort_engines.PROBE_PREFIX + version)
        tiers, main = tiers_paths(style), main_paths(style)
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        tiers_judge = test_abort_engines.Judge(tiers["ttf"], tiers["display_map"], boundary)
        main_judge = test_abort_engines.Judge(main["ttf"], main["display_map"], boundary)
        summary = {"version": version, "style": style, "groups": {}}
        for group, lines in corpus.items():
            counts = dict.fromkeys(OUTCOMES, 0)
            failed_runs, differs, examples = 0, 0, []
            for start in range(0, len(lines), 1000):
                batch = lines[start:start + 1000]
                tiers_shaped = probe_cases(probe, tiers["ttf"], [(text, None, None) for text in batch])
                main_shaped = probe_cases(probe, main["ttf"], [(text, None, None) for text in batch])
                for text, (ok, names, clusters), (_main_ok, main_names, main_clusters) in zip(batch, tiers_shaped,
                                                                                            main_shaped):
                    outcome, seen, _agree = tiers_judge.judge(names, clusters, text)
                    _main_outcome, main_seen, _main_agree = main_judge.judge(main_names, main_clusters, text)
                    counts[outcome] += 1
                    failed_runs += int(not ok)
                    differs += int(seen != main_seen)
                    if (outcome != OUTCOME_CORRECT or seen != main_seen) and len(examples) < 12:
                        examples.append({"input": text[:160], "tiers": seen[-120:], "main": main_seen[-120:],
                                         "outcome": outcome, "ok": ok})
            summary["groups"][group] = {"cases": len(lines), "outcomes": counts, "engine_failures": failed_runs,
                                        "differs_from_main": differs, "examples": examples}
        return summary
    except Exception as error:
        raise RuntimeError(f"engines_task({task[0]}, {task[1]}) failed: {error}") from error


def check_engines(arguments):
    """Every real engine version (2.6.4 .. 15.2.0) at its default budgets: tiers vs oracle vs main.

    Args:
        arguments: parsed arguments (styles, count, seed, jobs).
    """
    try:
        tasks = []
        for style in arguments.styles.split(","):
            corpus = oracle_corpus(style, arguments.count, arguments.seed + 2)
            corpus.pop(GROUP_SS02, None)
            for version in ALL_VERSIONS:
                tasks.append((version, style, corpus))
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            summaries = list(pool.map(engines_task, tasks))
        for summary in summaries:
            for group, entry in summary["groups"].items():
                print(f"[{summary['version']:>6} {summary['style']:7s} {group:9s}] {entry['cases']:6d}: "
                      + " ".join(f"{key} {value}" for key, value in entry["outcomes"].items())
                      + f" engine-failures {entry['engine_failures']} differs-from-main {entry['differs_from_main']}")
                for example in entry["examples"][:3]:
                    print("    ", example)
        print("report ->", write_json("engines.json", summaries))
        return summaries
    except Exception as error:
        raise RuntimeError(f"check_engines failed: {error}") from error


# --------------------------------------------------------------------------------------------- CoreText


def check_coretext(arguments):
    """CoreText (ctbatch): the tiers corpus (CoreText-comparable lines) and packed lines against the oracle.

    Args:
        arguments: parsed arguments (styles, count, seed).
    """
    try:
        import test_coretext

        test_coretext.SCRATCH_TEXT_FILE = os.path.join(ensure_dir(os.path.join(SCRATCH, "coretext")), "ct_cases.txt")
        report = {}
        for style in arguments.styles.split(","):
            paths = tiers_paths(style)
            main = main_paths(style)
            widths, display_map = testlib.load_display_map(paths["display_map"])
            _main_widths, main_map = testlib.load_display_map(main["display_map"])
            oracle = testlib.build_oracle_pattern(widths, test_harfbuzz.STYLE_BOUNDARY[style])
            corpus = oracle_corpus(style, arguments.count // 4, arguments.seed + 1)
            prefix = style_prefix(style)
            corpus["packed_ct"] = [SPACE.join([prefix + unit] * count)
                                   for unit in ("1+1=", "1" + "0" * W1 + "+1=", "1+1+1+1=", "-1.5+2=")
                                   for count in (10, 100, 300, 1000)]
            corpus.pop(GROUP_SS02, None)
            for group, lines in corpus.items():
                lines = [text for text in lines if test_coretext.coretext_comparable(text)]
                counts = dict.fromkeys(OUTCOMES, 0)
                failures = []
                differs = 0
                worst_growth = 0.0
                for start in range(0, len(lines), 2000):
                    batch = lines[start:start + 2000]
                    tiers_shaped = test_coretext.shape_with_coretext(paths["ttf"], batch)
                    main_shaped = test_coretext.shape_with_coretext(main["ttf"], batch)
                    for text, (names, clusters), (main_names, main_clusters) in zip(batch, tiers_shaped, main_shaped):
                        seen = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map),
                                                              False)
                        main_seen = test_abort_safety.visible_text(
                            testlib.decode_glyphs(main_names, main_clusters, text, main_map), False)
                        differs += int(seen != main_seen)
                        worst_growth = max(worst_growth, len(names) / max(1, len(text)))
                        outcome = test_abort_safety.classify(seen, text, oracle)
                        counts[outcome] += 1
                        if (outcome != OUTCOME_CORRECT or seen != main_seen) and len(failures) < 20:
                            failures.append({"input": text[:200], "seen": seen[-160:], "main": main_seen[-160:],
                                             "expected": oracle.render(text)[-160:], "outcome": outcome,
                                             "glyphs": len(names), "growth": round(len(names) / max(1, len(text)), 2)})
                report[f"{style} {group}"] = {"cases": len(lines), "outcomes": counts, "differs_from_main": differs,
                                              "worst_growth": round(worst_growth, 2), "failures": failures}
                print(f"[CoreText {style:7s} {group:10s}] {len(lines):6d} cases: "
                      + " ".join(f"{key} {value}" for key, value in counts.items())
                      + f" differs-from-main {differs} worst growth {worst_growth:.2f}x", flush=True)
                for failure in failures[:4]:
                    print("    ", failure)
        print("report ->", write_json("coretext.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_coretext failed: {error}") from error


# --------------------------------------------------------------------------------------------- run splits


def split_cases(prefix):
    """Return (line, split character) cases: NBSP / ZWSP / SHY inside long operands, signed tails, and lines
    that a 32,760-character piece limit cuts inside a long operand.

    Args:
        prefix: style prefix.
    """
    try:
        cases = []
        long_digits = "12345678901234567890123456789"
        for separator in (NBSP, ZWSP, SOFT_HYPHEN):
            for cut in (1, 5, 8, 9, 10, 19, 20, 21, 25, 28):
                operand = long_digits[:cut] + separator + long_digits[cut:]
                cases.append((prefix + operand + "+1=", separator))
                cases.append((prefix + "1+" + operand + "=", separator))
                cases.append((prefix + "-" + operand + ".5+1=", separator))
                cases.append(("Total:" + separator + prefix + operand + "-1+3=", separator))
            cases.append(("5" + separator + "-" + "1" * (W1 + 1) + "+2=", separator))
            cases.append(("10" + separator + "-" + "9" * W1 + "+5=", separator))
        return cases
    except Exception as error:
        raise RuntimeError(f"split_cases failed: {error}") from error


def check_split(arguments):
    """Shape every piece of a Firefox-style run split on its own (tiers and main); report what each shows.

    A split is the documented run-split class (RT5-B1/B2); this check answers whether the TIERS font shows
    anything main does not, i.e. whether the short tier treats a <= 20-digit piece differently.

    Args:
        arguments: parsed arguments (styles).
    """
    try:
        report = {}
        for style in arguments.styles.split(","):
            state = worker_state(style)
            rows = []
            differs = 0
            wrong_looking = 0
            for text, separator in split_cases(style_prefix(style)):
                pieces = text.split(separator)
                tiers_seen = separator.join(render_line(state["tiers"], state["tiers_map"], piece, None)[0]
                                            for piece in pieces)
                main_seen = separator.join(render_line(state["main"], state["main_map"], piece, None)[0]
                                           for piece in pieces)
                whole = state["oracle"].render(text)
                outcome = test_abort_safety.classify(tiers_seen, text, state["oracle"])
                differs += int(tiers_seen != main_seen)
                wrong_looking += int(outcome == OUTCOME_WRONG)
                rows.append({"input": text, "split": f"U+{ord(separator):04X}", "tiers": tiers_seen,
                             "main": main_seen, "whole_line_oracle": whole, "outcome": outcome})
            report[style] = {"cases": len(rows), "tiers_differs_from_main": differs,
                             "wrong_looking": wrong_looking, "rows": rows}
            print(f"[split {style}] {len(rows)} cases, tiers differs from main {differs}, WRONG-looking {wrong_looking}")
            for row in rows:
                if row["outcome"] == OUTCOME_WRONG:
                    print(f"    {row['split']} {row['input']!r} -> {row['tiers']!r} (main {row['main']!r})")
        print("report ->", write_json("split.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_split failed: {error}") from error


# --------------------------------------------------------------------------------------------- glyphs


def glyph_signature(font, glyph_name):
    """Return (advance, outline commands) of a glyph, or None if the font has no such glyph.

    Args:
        font: fontTools TTFont.
        glyph_name: glyph name.
    """
    try:
        from fontTools.pens.recordingPen import RecordingPen

        glyph_set = font.getGlyphSet()
        if glyph_name not in glyph_set:
            return None
        pen = RecordingPen()
        glyph_set[glyph_name].draw(pen)
        return font["hmtx"][glyph_name][0], tuple((operator, tuple(points)) for operator, points in pen.value)
    except Exception as error:
        raise RuntimeError(f"glyph_signature({glyph_name}) failed: {error}") from error


def restored_name(glyph_name):
    """Return the glyph UNHIDE restores a hidden glyph to, or None if the name is not a hidden tier glyph.

    Args:
        glyph_name: internal glyph name.
    """
    try:
        match = HIDDEN_DIGIT_PATTERN.match(glyph_name)
        if match:
            return f"cd{match['operand']}{match['sign']}_{match['value']}"
        match = HIDDEN_POINT_PATTERN.match(glyph_name)
        if match:
            return f"cp{match['operand']}P"
        match = HIDDEN_PAD_PATTERN.match(glyph_name)
        if match:
            return f"pad{match['operand']}"
        return None
    except Exception as error:
        raise RuntimeError(f"restored_name({glyph_name}) failed: {error}") from error


def check_glyphs(arguments):
    """Outline, advance, COLR and post-name checks of the glyphs the tiers add, in every style.

    Args:
        arguments: parsed arguments (unused).
    """
    try:
        from fontTools.ttLib import TTFont

        report = {}
        for style in (constants.STYLE_REGULAR, constants.STYLE_STRICT, constants.STYLE_LCD):
            paths = tiers_paths(style)
            font = testlib.open_font(paths["ttf"])
            raw = TTFont(paths["ttf"])
            internal_order = font.getGlyphOrder()
            post_names = raw.getGlyphOrder()
            _widths, display_map = testlib.load_display_map(paths["display_map"])
            gdef = font["GDEF"].table.GlyphClassDef.classDefs
            colr = font["COLR"].ColorLayers if "COLR" in font else {}
            hidden = [name for name in internal_order if restored_name(name)]
            internal = [name for name in internal_order if TIER_INTERNAL_PATTERN.match(name)]
            problems = []
            for name in hidden:
                target = restored_name(name)
                if glyph_signature(font, name) != glyph_signature(font, target):
                    problems.append(f"{name} draws unlike {target}")
                if gdef.get(name) != 2:
                    problems.append(f"{name} GDEF class {gdef.get(name)} (want 2, ligature)")
                if display_map.get(name) != display_map.get(target):
                    problems.append(f"{name} display {display_map.get(name)!r} != {target} {display_map.get(target)!r}")
                if (name in colr) != (target in colr):
                    problems.append(f"{name} COLR {name in colr} != {target} {target in colr}")
            for name in internal:
                advance, outline = glyph_signature(font, name)
                if advance or outline:
                    problems.append(f"{name} visible: advance {advance}, {len(outline)} outline commands")
                if "vmtx" in font and font["vmtx"][name][0]:
                    problems.append(f"{name} vertical advance {font['vmtx'][name][0]}")
            names_by_internal = dict(zip(internal_order, post_names))
            post_samples = {name: names_by_internal[name] for name in (hidden[:3] + hidden[-3:] + internal[:4])}
            bad_post = [name for name in hidden
                        if not names_by_internal[name].startswith(names_by_internal[restored_name(name)].split(".")[0])]
            report[style] = {"hidden": len(hidden), "internal": len(internal), "problems": problems[:40],
                             "problem_count": len(problems), "post_samples": post_samples,
                             "post_prefix_mismatch": bad_post[:20], "post_prefix_mismatch_count": len(bad_post)}
            print(f"[glyphs {style}] hidden {len(hidden)}, internal {len(internal)}, problems {len(problems)}, "
                  f"post-name prefix mismatches {len(bad_post)}; samples {post_samples}")
            for problem in problems[:10]:
                print("    ", problem)
        print("report ->", write_json("glyphs.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_glyphs failed: {error}") from error


# --------------------------------------------------------------------------------------------- main


def run_with_deep_stack(function, arguments):
    """Run one check in a thread with a large stack and recursion limit (the oracle recurses once per
    expression of a line, so packed lines of hundreds of expressions exceed Python's default limit).

    Args:
        function: the check.
        arguments: parsed arguments.
    """
    try:
        import threading

        outcome = {}

        def runner():
            """Thread body: run the check and keep its result or error."""
            try:
                outcome["result"] = function(arguments)
            except Exception as thread_error:
                outcome["error"] = thread_error

        sys.setrecursionlimit(DEEP_RECURSION_LIMIT)
        threading.stack_size(DEEP_STACK_BYTES)
        thread = threading.Thread(target=runner)
        thread.start()
        thread.join()
        if "error" in outcome:
            raise outcome["error"]
        return outcome.get("result")
    except Exception as error:
        raise RuntimeError(f"run_with_deep_stack({getattr(function, '__name__', function)}) failed: {error}") from error


def main(argv=None):
    """Parse arguments and run the requested checks.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("checks", nargs="+")
        parser.add_argument("--versions", default=SWEEP_VERSIONS)
        parser.add_argument("--styles", default=",".join(STYLES))
        parser.add_argument("--full", action="store_true")
        parser.add_argument("--samples", type=int, default=24)
        parser.add_argument("--jobs", type=int, default=3)
        parser.add_argument("--count", type=int, default=20000)
        parser.add_argument("--seed", type=int, default=606)
        arguments = parser.parse_args(argv)
        checks = {"oracle": check_oracle, "sweep": check_sweep, "lencap": check_lencap, "coretext": check_coretext,
                  "split": check_split, "glyphs": check_glyphs, "engines": check_engines,
                  "decimal": check_decimal, "expandcaps": check_expandcaps, "cgj": check_cgj}
        if arguments.checks == ["list"]:
            print(__doc__)
            return 0
        for name in arguments.checks:
            print(f"===== {name} =====", flush=True)
            run_with_deep_stack(checks[name], arguments)
        return 0
    except Exception as error:
        raise RuntimeError(f"attack_tiers main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
