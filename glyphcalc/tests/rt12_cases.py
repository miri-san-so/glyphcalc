#!/usr/bin/env python3
"""RT12: red-team attacks on the v4 running-total-register multiplication (D67).

Shapes every line on the candidate (v4 fonts) and the baseline (v3.4 tag), decodes both by glyph ID through their
display maps, classifies each against the Oracle (the v3.4 input policy) and, for digit-only products, against Python's
exact integer product.

Usage:
    GLYPHCALC_REPO=<worktree> rt12_cases.py ATTACK [--jobs N] [--styles Regular,Strict,LCD] [--features plain,ss01,ss02]
                                           [--new FONT_DIR] [--out DIR] [--limit N]
ATTACK: products, edge, syntax, features, all.
Helpers come from the v4 checker tools (lib4.py, check_lib.py), found through RT12_CHECK_DIR.
Labels: MEASURED = run on this machine.
Verdict classes per line (candidate against baseline):
    WRONG        the candidate shows digits that are not the Oracle's result (critical)
    PRODUCT      a digit-only A x B shows a result that is not Python's A * B
    LOST         the baseline showed the right result, the candidate does not
    GAINED       the baseline did not show the right result, the candidate does
    CHANGED      any other difference of the visible signature
"""

import argparse
import concurrent.futures
import itertools
import json
import os
import random
import sys
import tempfile
import time

CHECK_DIR = os.environ.get("RT12_CHECK_DIR", "/private/tmp/claude-501/s/017868631822/scratchpad/v4/check")
sys.path.insert(0, CHECK_DIR)

import lib4  # noqa: E402
import check_lib  # noqa: E402
import test_abort_safety  # noqa: E402

TIMES = "\u00d7"
NBSP = "\u00a0"
ZWSP = "\u200b"
ZWJ = "\u200d"
ZWNJ = "\u200c"
STYLES_ALL = ("Regular", "Strict", "LCD")
EXTRA_FEATURES = {"liga_off": {"liga": False}, "rlig_off": {"rlig": False}, "calt_off": {"calt": False},
                  "all_off": {"liga": False, "rlig": False, "calt": False}}
PRODUCT_FEATURES = ("plain", "liga_off", "rlig_off", "calt_off", "all_off")
OPERATORS = ("*", TIMES)
SEED = 12004
MAX_EXAMPLES = 12
MAX_JOBS = 3
KEY_WRONG = "WRONG"
KEY_PRODUCT = "PRODUCT"
KEY_WRONG_SAME = "wrong_same_as_v3.4"
KEY_LOST = "LOST"
KEY_GAINED = "GAINED"
KEY_CHANGED = "CHANGED"
KEY_EQUAL = "equal"
KEY_LINES = "lines"
OLD_PATH = os.environ.get("RT12_OLD", "git:v3.4")
NEW_PATH = os.environ.get("RT12_NEW", "")
CHUNK = 400
SS01 = "ss01"
RANDOM_COUNT = 20000
SS02 = "ss02"

for _name, _features in EXTRA_FEATURES.items():
    check_lib.FEATURE_SETS[_name] = _features


def prefix_of(style):
    """Return the sentinel prefix of a style ("" or "=").

    Args:
        style: style name.
    """
    try:
        return lib4.style_prefix(style)
    except Exception as error:
        raise RuntimeError(f"prefix_of failed: {error}") from error


def digits_of(source, length, zero_rate=0.0):
    """Return a digit string of the given length without a leading zero.

    Args:
        source: random.Random.
        length: digit count.
        zero_rate: probability of a zero at a non-leading place.
    """
    try:
        first = source.choice("123456789")
        rest = "".join("0" if source.random() < zero_rate else source.choice("0123456789") for _ in range(length - 1))
        return first + rest
    except Exception as error:
        raise RuntimeError(f"digits_of failed: {error}") from error


def operand_patterns(length, source):
    """Return a list of adversarial operands of one length.

    Args:
        length: digit count.
        source: random.Random.
    """
    try:
        found = ["9" * length, "1" * length, "1" + "0" * (length - 1), "5" * length, "8" * length,
                 ("90" * length)[:length], ("9" + "0" * length)[:length],
                 ("9" * (length - 1) + "1") if length > 1 else "9",
                 digits_of(source, length), digits_of(source, length), digits_of(source, length, 0.5),
                 digits_of(source, length, 0.8)]
        if length > 2:
            found.append("1" + "0" * (length - 2) + "1")
            found.append("9" + "0" * (length - 2) + "9")
        return found
    except Exception as error:
        raise RuntimeError(f"operand_patterns failed: {error}") from error


def product_lines():
    """Return (text, left, right) for every length pair 1..20 x 1..20 with adversarial patterns, both operators."""
    try:
        source = random.Random(SEED)
        lines = []
        for left_len, right_len in itertools.product(range(1, 21), repeat=2):
            lefts = operand_patterns(left_len, source)
            rights = operand_patterns(right_len, source)
            picks = [(lefts[0], rights[0]), (lefts[2], rights[0]), (lefts[0], rights[2]), (lefts[2], rights[2])]
            for _round in range(8):
                picks.append((source.choice(lefts), source.choice(rights)))
            for index, (left, right) in enumerate(picks):
                operator = OPERATORS[(index + left_len + right_len) % 2]
                lines.append((f"{left}{operator}{right}=", left, right))
        return lines
    except Exception as error:
        raise RuntimeError(f"product_lines failed: {error}") from error


def edge_product_lines():
    """Return (text, left, right) edge products; left and right are None when the line is not a plain digit product."""
    try:
        source = random.Random(SEED + 1)
        lines = []
        for length in range(1, 21):
            nine = "9" * length
            seq = digits_of(source, length)
            for operator in OPERATORS:
                lines.append((f"1{operator}{nine}=", "1", nine))
                lines.append((f"{nine}{operator}1=", nine, "1"))
                lines.append((f"0{operator}{nine}=", "0", nine))
                lines.append((f"{nine}{operator}0=", nine, "0"))
                lines.append((f"1{operator}{seq}=", "1", seq))
                lines.append((f"{seq}{operator}1=", seq, "1"))
                lines.append((f"{seq}{operator}{seq}=", seq, seq))
        for left_exp, right_exp in itertools.product(range(0, 20), repeat=2):
            left, right = "1" + "0" * left_exp, "1" + "0" * right_exp
            lines.append((f"{left}*{right}=", left, right))
        for left_exp in range(0, 20):
            left = "1" + "0" * left_exp
            lines.append((f"{left}{TIMES}{'9' * 20}=", left, "9" * 20))
            lines.append((f"{'9' * 20}{TIMES}{left}=", "9" * 20, left))
        for length in range(2, 21):
            for zeros in (1, length // 2, length - 1):
                zeros = max(1, min(length - 1, zeros))
                lead = "0" * zeros + "7" * (length - zeros)
                lines.append((f"{lead}{TIMES}333=", None, None))
                lines.append((f"333{TIMES}{lead}=", None, None))
                lines.append((f"{lead}*{lead}=", None, None))
            lines.append((f"{'0' * length}{TIMES}{'0' * length}=", None, None))
            lines.append((f"{'0' * length}*5=", None, None))
        for length in range(1, 21):
            rep = "1" * length
            lines.append((f"{rep}*{rep}=", rep, rep))
        for number in range(0, 1001):
            lines.append((f"{number}*{number}=", str(number), str(number)))
        return lines
    except Exception as error:
        raise RuntimeError(f"edge_product_lines failed: {error}") from error


def syntax_lines():
    """Return malformed and near-miss syntax lines around the multiplication operator (no sentinel prefix)."""
    try:
        nines = "9" * 20
        base = [
            "12x34=", "12X34=", "12\u2715" + "34=", "12\u2716" + "34=", "12\u22c5" + "34=", "12\u00b7" + "34=",
            "12\u2217" + "34=", "12\u2062" + "34=", "12\u2a2f" + "34=", "12 * 34=", "12 \u00d7 34=", "12* 34=", "12 *34=",
            "12  *  34=", "12**34=", "12*=34", "12*34==", "12*34=?", "12*34=?=", "=12*34=", "12=*34=", "12*=",
            "*34=", "\u00d734=", "12*34", "12*34=5", "12*34=408", "12*34=409", "12*34=4 08", "12*34=-408",
            "2*3*4=", "2*3*4*5=", "2\u00d73\u00d74=", "2*3\u00d74=", "2*3+4=", "2+3*4=", "2*3-4=", "2-3*4=", "2*3/4=",
            "6/2*3=", "6\u00f72*3=", "2*3\u00f72=", "2*3=4*5=", "2*3=2*3=", "2*3=6*7=", "1+2=3*4=", "1+1=2*2=",
            "1.5*2=", "2*1.5=", "1.5*1.5=", ".5*2=", "2*.5=", "-2*3=", "2*-3=", "+2*3=", "2*+3=", "2*\u22123=",
            "\u22122*3=", "2\u22123*4=", "2*3.=", "2.*3=", "1,000*2=", "2*1,000=", "1_000*2=", "1 000*2=",
            "(2*3)=", "2*(3)=", "(2)*3=", "[2]*3=", "2*3)=", "((2*3=", "2*3=)", "a2*3=", "2*3a=", "2a*3=", "2*a3=",
            "2*3=a", "x2*3=", "2*3=x", "2*3=2*3", "2*3==", "2*3===", "==2*3=", "2 *3 =", "2*3 =",
            nines + "*" + nines + "=", "9" * 21 + "*3=", "3*" + "9" * 21 + "=", "9" * 21 + "*" + "9" * 21 + "=",
            "9" * 25 + "*9=", "1" + "0" * 20 + "*1=", "1*1" + "0" * 20 + "=", "0" * 21 + "*1=", "1*" + "0" * 21 + "=",
            "0" * 20 + "*" + "0" * 20 + "=", "0" * 19 + "1*" + "0" * 19 + "1=", "0" * 25 + "1*1=",
            "123456789012345678901*2=", "2*123456789012345678901=", "12345678901234567890*98765432109876543210=",
            "\u0661\u0662*\u0663\u0664=", "\u0967*\u0968=", "\uff11\uff12*\uff13\uff14=", "\U0001d7d0*\U0001d7d1=",
            "\u00b2*3=", "2*\u00b3=", "\u2082*3=", "\u2460*3=", "2*\u2462=", "\u0032\u20e3*3=",
            "1" + ZWSP + "2*34=", "12" + ZWSP + "*34=", "12*" + ZWSP + "34=", "12*34" + ZWSP + "=", "12*34=" + ZWSP,
            "1" + ZWJ + "2*34=", "12" + ZWJ + "*34=", "12*" + ZWJ + "34=", "12*34" + ZWJ + "=", "12*34=" + ZWJ + "5",
            "1" + ZWNJ + "2*34=", "12" + ZWNJ + "*34=", "12*" + ZWNJ + "34=", "12*34" + ZWNJ + "=",
            "12\u00ad*34=", "12*\u00ad34=", "12*34\u00ad=", "12\u2060*34=", "12*\u206034=", "12*34\u2060=", "12\ufeff*34=",
            "12*\ufeff34=", "12*34=\ufeff", "12\ufe0f*34=", "12*34\ufe0f=", "12*\ufe0e34=", "12\u180e*34=", "12\u034f*34=",
            "12\u200e*34=", "12*\u200e34=", "12*34\u200e=", "12\u200f*34=", "12*34\u200f=", "\u202a12*34=\u202c",
            "\u202b12*34=\u202c", "\u202d12*34=\u202c", "\u202e12*34=\u202c", "\u206612*34=\u2069", "\u206712*34=\u2069",
            "\u206812*34=\u2069", "12*34=\u202e", "12*\u202e34=", "12\u0301*34=", "12*\u030134=", "12*34\u0301=",
            "12*34=\u0301", "12*34=\u0338", "12*34\u0338=", "12\u0338*34=", "12*\u033834=", "1\u03052*34=", "12*34=\u0305",
            "12*34=\u20dd", "12\u20dd*34=", "\u200b12*34=", "\u200b\u200b12*34=", "\u200d12*34=", "\u200f12*34=",
            "\u202e12*34=", "\u00a012*34=", NBSP + NBSP + "12*34=", "\u200312*34=", "\u202f12*34=", "\u300012*34=",
            "\t12*34=", "\n12*34=", "\r\n12*34=", "12*34=\n", "12*34=\n5", "12*\n34=", "12\n*34=", "12\t*\t34=",
            "x 12*34=", "x12*34=", "x 2 * 3 =", "x 2 x 3=", "2 x 3=", "2 X 3=", "2 x3=", "2x 3=", "10 - 3*2=",
            "10 + 3*2=", "1 + 2*3=", "1 * 2*3=", "1*2 * 3=", "5 \u00d7 6 \u00d7 7=", "5 x 6 * 7=", "5 * 6 x 7=",
            "The area is 12*34= sqm", "Total: 12*34=408", "Total: 12*34= 408", "price 12*34=$408", "12*34=$408",
            "12*34=,5", "12*34=.5", "12*34=-5", "12*34= 5", "12*34= -5", "12*34= .5", "12*34= $5",
            "12*34= 56*78=", "12*34=56*78=", "12*34= x 56*78=", "12*34=\u00d756=", "12*34=*56=",
            "12*34=?", "12*34= ?", "12*34=?5", "1*1=?", "0*0=?", "0*5=?", "7*8=?9",
            "12*34=\u00d7", "12*34=*", "12*34=+5=", "12*34=+5", "1+2*34=", "1+2*3+4=", "1*2+3*4=", "1*2+3=",
            "1-2*3=", "1*2-3=", "9+9*9+9=", "9*9+9*9=", "9*9-9*9=", "9*9=9*9=",
            "2*3=\u00d7", "2\u00d7\u00d73=", "2**3=", "2*\u00d73=", "2\u00d7*3=", "2*x3=", "2x*3=", "2*3x=", "2*3\u00d7=",
            "\u00d7\u00d7=", "**=", "*=", "=*", "=*=", "===", "*3*=", "3*", "*3", "3*=3", "3*3", "3 * 3",
            "1\u00d71=", "1*1=", "1\u00d71=1", "1\u00d71 =", "1 \u00d71=", "1\u00d7 1=",
            "00*00=", "01*01=", "001*001=", "0*1=", "1*0=", "00*1=", "1*00=", "0001*0001=",
            "12*34=\u2800", "12*34=\u3164", "12*34=\u115f", "\u0e5112*34=",
            "\u0661\u0662*34=", "12*\u0663\u0664=", "\uff11\uff12*34=", "12*\uff13\uff14=", "12\uff0a34=", "12\uff0a\uff13\uff14=",
            "12\u204e34=", "12\u2022" + "34=", "12\u2219" + "34=", "12\u00d7\u00d734=",
            "12\u00d7\ufe0f34=", "12\u00d7\u20e334=",
            "\u00d7\u00d7\u00d7", "12*34=" + "=" * 5, "=" * 5 + "12*34=",
            "1 2*34=", "12*3 4=", "1 2 * 3 4=",
            "12*34=1000", "1000*1000=", "1000*1000=1000000", "100*100=10000=",
            "5*5=5*5=5*5=", "5*5=5*5=5*5=5*5=5*5=5*5=", "5*5= 5*5= 5*5= 5*5= 5*5= 5*5= 5*5= 5*5=",
            "1*1= 2*2= 3*3= 4*4= 5*5= 6*6= 7*7= 8*8= 9*9=",
            "9*9=" * 3, "9*9= 9*9= 9*9=", "2*3= 4+5= 6/2= 7-1= 8*8=", "2*3=,4*5=", "2*3=;4*5=", "2*3=.4*5=",
            nines + "*" + nines + "= " + nines + "*" + nines + "=", "1*1=" * 20,
        ]
        return base
    except Exception as error:
        raise RuntimeError(f"syntax_lines failed: {error}") from error


FUZZ_TOKENS = ("0", "1", "2", "5", "9", "99", "123", "00", "*", "*", TIMES, "x", "X", "=", "=", "+", "-", "\u2212", "/", "\u00f7",
               ".", ",", " ", " ", NBSP, "a", "Z", "(", ")", "$", "?", "\n", ZWSP, ZWJ, ZWNJ, "\u00ad", "\u202e", "\u2066",
               "\u0301", "\u0305", "\u0338", "\ufe0f", "\u0661", "\uff13", "\u00b2", "\u2460", "\u2212\u2212", "**", "==")
FUZZ_SEEDS = ("12*34=", "999*999=", "7*8=", "2*3*4=", "12*34=408", "1+2*3=", "10/3*2=", "5*5= 6*6=")


def random_lines(count, seed):
    """Return (text, left, right) random 1..20 x 1..20 products with mixed zero rates and operators.

    Args:
        count: number of lines.
        seed: random seed.
    """
    try:
        source = random.Random(seed)
        lines = []
        for _index in range(count):
            left = digits_of(source, source.randint(1, 20), source.choice((0.0, 0.0, 0.3, 0.7)))
            right = digits_of(source, source.randint(1, 20), source.choice((0.0, 0.0, 0.3, 0.7)))
            lines.append((f"{left}{source.choice(OPERATORS)}{right}=", left, right))
        return lines
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


def fuzz_lines(count, seed):
    """Return mutated and token-soup lines around the multiplication syntax (no sentinel prefix).

    Args:
        count: number of lines.
        seed: random seed.
    """
    try:
        source = random.Random(seed)
        lines = []
        for _index in range(count):
            if source.random() < 0.5:
                line = "".join(source.choice(FUZZ_TOKENS) for _ in range(source.randint(3, 24)))
            else:
                line = list(source.choice(FUZZ_SEEDS))
                for _edit in range(source.randint(1, 3)):
                    spot = source.randint(0, len(line))
                    action = source.choice(("insert", "delete", "replace"))
                    if action == "insert" or not line:
                        line.insert(spot, source.choice(FUZZ_TOKENS))
                    elif action == "delete":
                        del line[min(spot, len(line) - 1)]
                    else:
                        line[min(spot, len(line) - 1)] = source.choice(FUZZ_TOKENS)
                line = "".join(line)
            lines.append(line)
        return lines
    except Exception as error:
        raise RuntimeError(f"fuzz_lines failed: {error}") from error


DIRECTIONS = ("ltr", "rtl", "ttb", "btt")
SCRIPT_PREFIXES = ("", "\u05e9\u05dc\u05d5\u05dd ", "\u0645\u0631\u062d\u0628\u0627 ", "\u05e9", "\u0627", "\u4e2d ", "\u0e01 ",
                   "\u200f", "\u202b", "\u2067")
DIRECTION_BODIES = ("12*34=", "999*999=", "99999999999999999999*99999999999999999999=", "7\u00d78=", "2*3*4=", "5+5=",
                    "100/8=", "12*34= 56*78=")


def shape_forced(side, text, direction, feature):
    """Return the visible signature of a line shaped with a forced direction (and guessed script).

    Args:
        side: lib4.Side.
        text: line.
        direction: ltr, rtl, ttb or btt.
        feature: feature name.
    """
    try:
        import uharfbuzz
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        buffer.direction = direction
        uharfbuzz.shape(side.shaper.hb_font, buffer, check_lib.FEATURE_SETS[feature])
        ids = [info.codepoint for info in buffer.glyph_infos]
        clusters = [info.cluster for info in buffer.glyph_infos]
        advances = [(position.x_advance, position.y_advance) for position in buffer.glyph_positions]
        return tuple((side.shaper.outline_hash(glyph), advance, cluster)
                     for glyph, advance, cluster in zip(ids, advances, clusters)
                     if side.shaper.outline_hash(glyph) or any(advance))
    except Exception as error:
        raise RuntimeError(f"shape_forced failed: {error}") from error


def run_directions(styles, new_path):
    """Compare candidate and baseline under forced directions and script prefixes; return counters and examples.

    Args:
        styles: style names.
        new_path: candidate font directory.
    """
    try:
        global NEW_PATH
        NEW_PATH = new_path
        counts = {KEY_LINES: 0, KEY_EQUAL: 0, KEY_CHANGED: 0}
        examples = []
        for style in styles:
            old_side, new_side, _oracles = world(style)
            prefix = prefix_of(style)
            for script_prefix, body, direction, feature in itertools.product(SCRIPT_PREFIXES, DIRECTION_BODIES,
                                                                              DIRECTIONS, ("plain", SS02)):
                text = script_prefix + prefix + body
                counts[KEY_LINES] += 1
                if shape_forced(new_side, text, direction, feature) == shape_forced(old_side, text, direction, feature):
                    counts[KEY_EQUAL] += 1
                else:
                    counts[KEY_CHANGED] += 1
                    if len(examples) < MAX_EXAMPLES:
                        examples.append({"style": style, "text": text, "direction": direction, "feature": feature})
        return {"counts": counts, "examples": examples}
    except Exception as error:
        raise RuntimeError(f"run_directions failed: {error}") from error


HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
PACKED_REPEATS = (1, 2, 3, 5, 8, 12, 20, 30, 45, 70, 100)
ABORT_VERSIONS = "2.6.4,3.4.0,8.0.0,11.0.0,15.2.0"
NINES = "9" * 20
SWEEP_BODIES = (f"{NINES}*{NINES}=", f"{NINES}\u00d7{NINES}=", f"1{'0' * 19}*{NINES}=", f"{NINES}*1{'0' * 19}=",
                f"{'5' * 20}*{'8' * 20}=", f"{'90' * 10}*{NINES}=", f"{NINES}*{'90' * 10}=", f"{'1' * 20}*{'1' * 20}=",
                f"{NINES}*9=", f"9*{NINES}=", f"{NINES}*1=", f"1*{NINES}=", f"{NINES}*0=", f"0*{NINES}=",
                f"{'9' * 19}*{NINES}=", f"{NINES}*{'9' * 19}=", f"{'9' * 10}*{'9' * 10}=", f"{'9' * 12}*{'9' * 8}=",
                "99*99=", "9*9=", "12*34=", "999*999=", "1000*1000=", "0*0=", "007*008=", f"{'0' * 19}1*{'0' * 19}1=",
                f"{'9' * 21}*3=", f"3*{'9' * 21}=", f"{'9' * 21}*{'9' * 21}=", "2*3*4=", "2*3+4=", "2+3*4=",
                "6/2*3=", "2*6/3=", "2*3= 4*5=", "2*3=4*5=", "12*34=408=", "1+1=2*2=", "9*9=?", "2*3=?",
                f"{NINES}*{NINES}=1", f"{NINES}*{NINES}=?", f"x {NINES}*{NINES}= y 9*9=")
PACKED_UNITS = (f"{NINES}*{NINES}= ", f"{NINES}\u00d7{NINES}= ", f"1{'0' * 19}*{NINES}= ", f"{NINES}*9= ", f"9*{NINES}= ",
                f"{'5' * 20}*{'8' * 20}= ", f"{'9' * 10}*{'9' * 10}= ", "999*999= ", "12*34= ", "9*9= ",
                f"{NINES}*{NINES}= 9+9= ", f"7*8= 100/8= {NINES}*{NINES}= ", f"{NINES}*{NINES}= {NINES}+{NINES}= ")


def sweep_corpus(style, kind):
    """Return the cut4 corpus of RT12 (replaces cut4.build_corpus): 20 x 20 shapes, malformed lines, packed lines.

    Args:
        style: style name.
        kind: corpus kind (ignored).
    """
    try:
        prefix = prefix_of(style)
        lines = [prefix + body for body in SWEEP_BODIES]
        lines.append(" ".join(prefix + body for body in (f"{NINES}*{NINES}=", "9*9=", "123*456=", "7*8=")))
        lines.append(" ".join(prefix + body for body in (f"{'9' * 10}*{'9' * 10}=", "12+34=", "5*5=", "100/8=")))
        lines.append(" ".join(prefix + body for body in (f"{NINES}*{NINES}=",) * 3))
        return lines
    except Exception as error:
        raise RuntimeError(f"sweep_corpus failed: {error}") from error


DIV_SWEEP_BODIES = (f"{NINES}/{NINES}=", f"{NINES}/1{'0' * 19}=", f"{NINES}/{'9' * 19}=", f"{NINES}/1001=", f"{NINES}/1000=",
                    f"1/{'9' * 20}=", f"{NINES}/{'9' * 4}=", f"{NINES}\u00f77919=", f"{NINES}/12345678901234567890=",
                    f"{'1' * 20}/{'7' * 20}=", f"{NINES}/{'0' * 19}7=", f"{NINES}/{'0' * 20}=", "1/12345=", "100/10000=",
                    "10000/10000=", "1/3333=", "1/1024=", "1/100000000=", "9/10000000000000000000=", "1/0001=",
                    "5/0000=", f"1/{'0' * 21}7=", f"{'9' * 21}/1234=", "1/1234=5", "1/1234=?", "1/1234*5=", "5*1/1234=",
                    "1/1234/5=", "-1/1234=", "1.5/1234=", "1/12.34=", "1/12345=2/12345=", "17/5=", "1000/37=", "1/97=",
                    "1/12345= 22/7= 1/1234=", f"x {NINES}/12345= y 7/3=", f"{NINES}/{'8' * 20}= " * 3,
                    f"{NINES}*{NINES}= {NINES}/{NINES}=")


def div_sweep_corpus(style, kind):
    """Return the cut4 division corpus of RT12 (replaces cut4.build_corpus).

    Args:
        style: style name.
        kind: corpus kind (ignored).
    """
    try:
        prefix = prefix_of(style)
        lines = []
        for body in DIV_SWEEP_BODIES:
            lines.append(" ".join(prefix + part for part in body.split(" ")) if " " in body and "x " not in body
                         else prefix + body)
        return lines
    except Exception as error:
        raise RuntimeError(f"div_sweep_corpus failed: {error}") from error


def run_abort(styles, jobs, new_path, report, division=False):
    """Run cut4 (forced budget cuts on five HarfBuzz engines) with the RT12 corpus.

    Args:
        styles: comma-separated style names.
        jobs: worker count.
        new_path: candidate font directory.
        report: JSON report path.
    """
    try:
        import cut4
        cut4.build_corpus = div_sweep_corpus if division else sweep_corpus
        return cut4.main(["--font", new_path, "--styles", styles, "--jobs", str(jobs), "--versions", ABORT_VERSIONS,
                          "--samples", "200", "--tail", "400", "--report", report])
    except Exception as error:
        raise RuntimeError(f"run_abort failed: {error}") from error


def run_engines(styles, new_path, scratch, count):
    """Shape random products and syntax lines on the six real HarfBuzz builds and check every product exactly.

    Args:
        styles: style names.
        new_path: candidate font directory.
        scratch: scratch directory.
        count: random products per style.
    """
    try:
        import test_hb_versions
        import testlib
        totals = {}
        examples = []
        fontset = lib4.resolve_fontset(new_path)
        for style in styles:
            side = lib4.Side(fontset[style], style)
            oracle = lib4.get_v34_oracle(style, "plain")
            prefix = prefix_of(style)
            products = [(prefix + text, left, right) for text, left, right in random_lines(count, SEED + 6)]
            products += [(prefix + text, left, right) for text, left, right in product_lines()[::5]]
            lines = [text for text, _left, _right in products] + [prefix + text for text in syntax_lines()]
            expected = {text: text + str(int(left) * int(right)) for text, left, right in products}
            for version in HB_VERSIONS:
                _reported, shaped, _stderr = test_hb_versions.run_driver(version, fontset[style]["ttf"], lines, scratch)
                for text, (flag, names, clusters) in zip(lines, shaped):
                    seen = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, side.display),
                                                          False)
                    outcome = test_abort_safety.classify(seen, text, oracle)
                    if text in expected and seen != expected[text]:
                        outcome = "PRODUCT_MISMATCH:" + outcome
                    key = f"{style}/{version}/{outcome}"
                    totals[key] = totals.get(key, 0) + 1
                    if (outcome == test_abort_safety.OUTCOME_WRONG or outcome.startswith("PRODUCT")) and len(examples) < MAX_EXAMPLES:
                        examples.append({"style": style, "version": version, "text": text[:120], "seen": seen[:200]})
        return {"totals": totals, "wrong_examples": examples}
    except Exception as error:
        raise RuntimeError(f"run_engines failed: {error}") from error


def run_engdiv(styles, new_path, scratch, count):
    """Shape divisions on the six real HarfBuzz builds; judge each line as correct / nothing / other against the oracle.

    Reports separately lines with a 4+ digit divisor (long) and 1..3 digit divisors (short) and packed long lines.

    Args:
        styles: style names.
        new_path: candidate font directory.
        scratch: scratch directory.
        count: random long divisions per style.
    """
    try:
        import test_hb_versions
        import testlib
        totals = {}
        examples = []
        fontset = lib4.resolve_fontset(new_path)
        source = random.Random(SEED + 11)
        for style in styles:
            side = lib4.Side(fontset[style], style)
            prefix = prefix_of(style)
            oracles = lib4.get_oracles(style, "plain")
            longs = [prefix + text for text, _l, _r in long_div_lines(count, SEED + 12)]
            shorts = [f"{prefix}{digits_free(source, source.randint(1, 20))}{source.choice(DIV_OPERATORS)}"
                      f"{digits_free(source, source.randint(1, 3), 0.2, True)}=" for _ in range(count)]
            packed = [" " + " ".join(prefix + f"{'9' * 20}/{digits_free(source, width)}=" for width in (4, 9, 20)) * repeats
                      for repeats in (1, 3, 8, 20, 40)]
            packed += [" " + (prefix + f"{'9' * 20}/{'9' * 20}= ") * repeats for repeats in (1, 5, 20, 60)]
            groups = {"long": longs, "short": shorts, "packed": packed}
            for version in HB_VERSIONS:
                for group, lines in groups.items():
                    _reported, shaped, _stderr = test_hb_versions.run_driver(version, fontset[style]["ttf"], lines,
                                                                              scratch)
                    for text, (flag, names, clusters) in zip(lines, shaped):
                        seen = test_abort_safety.visible_text(
                            testlib.decode_glyphs(names, clusters, text, side.display), False)
                        expected = lib4.expected_text(oracles, text)
                        outcome = "correct" if seen == expected else ("nothing" if seen == text else "OTHER")
                        key = f"{style}/{version}/{group}/{outcome}"
                        totals[key] = totals.get(key, 0) + 1
                        if outcome == "OTHER" and len(examples) < MAX_EXAMPLES:
                            examples.append({"style": style, "version": version, "text": text[:100], "seen": seen[:160],
                                             "expected": expected[:160]})
        return {"totals": totals, "wrong_examples": examples}
    except Exception as error:
        raise RuntimeError(f"run_engdiv failed: {error}") from error


OPS_FORMULA = {"2.6.4": (64, 1024), "3.4.0": (1024, 16384), "8.0.0": (1024, 16384), "11.0.0": (1024, 16384),
               "14.2.1": (4096, 65536), "15.2.0": (65536, 524288)}
SHARE_SHAPES = ((3, 11), (2, 12), (3, 12), (3, 10), (4, 9), (1, 20), (2, 19), (5, 5), (8, 8), (10, 10), (20, 20), (1, 12),
                (3, 13), (2, 11), (4, 11))
ADDSUB_WIDTH = 160


def addsub_share_lines():
    """Return worst-case addition, subtraction and chain lines (no prefix): 160-digit operands, 4-operand chains, fractions."""
    try:
        wide, fraction = "9" * ADDSUB_WIDTH, "9" * 8
        lines = [f"{wide}+{wide}=", f"{wide}-{wide}=", f"1{'0' * 159}-1=", f"{wide}+{wide}+{wide}+{wide}=",
                 f"{wide}-{wide}-{wide}-{wide}=", f"-{wide}+{wide}-{wide}+{wide}=", f"{wide}.{fraction}+{wide}.{fraction}=",
                 f"{wide}.{fraction}-1.{fraction}=", f"{'9' * 80}+{'9' * 80}+{'9' * 80}+{'9' * 80}=", "9+9+9+9=",
                 f"{wide}+1=", f"1+{wide}=", f"{'5' * 160}-{'4' * 160}=", f"{wide}.99999999+{wide}.99999999+1.1+2.2="]
        return lines
    except Exception as error:
        raise RuntimeError(f"addsub_share_lines failed: {error}") from error


def run_opshare(styles, new_path, scratch):
    """Measure the worst op share (unlimited-budget ops / the engine's natural max_ops) on six HarfBuzz probes.

    Args:
        styles: style names.
        new_path: candidate font directory.
        scratch: scratch directory.
    """
    try:
        import test_abort_engines as engines
        import testlib
        import check_abort
        os.makedirs(scratch, exist_ok=True)
        engines.WORK_DIR = scratch
        fontset = lib4.resolve_fontset(new_path)
        source = random.Random(SEED + 20)
        mul_lines = [text for _l, _r, text in check_abort.share_lines()]
        div_lines = ([text for text, _l, _r in long_div_lines(300, SEED + 21)] + list(DIV_SWEEP_BODIES)
                     + [f"{'9' * 20}/{'9' * 20}=", f"{'9' * 20}/{'9' * 19}=", f"{'9' * 20}/1{'0' * 19}=", f"1/1{'0' * 19}=",
                        f"{'9' * 20}/{'1' * 20}=", f"{'9' * 20}/1{'0' * 18}1=", f"{'9' * 20}/1001=", "999/997=", "99999999999999999999/997="])
        add_lines = addsub_share_lines()
        report = {}
        for version, (factor, floor) in OPS_FORMULA.items():
            probe = engines.find_probe(version)
            if probe is None:
                continue
            for style in styles:
                prefix = prefix_of(style)
                nameless = testlib.nameless_font_copy(fontset[style]["ttf"],
                                                      os.path.join(scratch, f"{version}-{style}.ttf"))[0]

                def measure(lines, features=""):
                    texts = [prefix + text for text in lines]
                    rows = engines.run_probe(probe, nameless, [(text, engines.UNLIMITED) for text in texts], features)
                    return sorted(((100.0 * ops / max(factor * len(text), floor), ops, text)
                                   for text, (_ok, ops, _n, _c) in zip(texts, rows)), reverse=True)

                # a small hill climb on the multiplication shapes
                best_mul = measure(mul_lines)[0]
                for left_len, right_len in SHARE_SHAPES:
                    pool = [("9" * left_len, "9" * right_len)] + [
                        ("".join(source.choice(weights) for _ in range(left_len)),
                         "".join(source.choice(weights) for _ in range(right_len)))
                        for weights in ("0123456789", "9", "89", "09", "19", "5679") * 12]
                    pool = [(first if first[0] != "0" else "1" + first[1:], second if second[0] != "0" else "1" + second[1:])
                            for first, second in pool]
                    for _round in range(6):
                        ranked = measure([f"{first}{TIMES}{second}=" for first, second in pool])
                        if ranked[0][0] > best_mul[0]:
                            best_mul = ranked[0]
                        elite = [tuple(item[len(prefix):-1].split(TIMES)) for item in [r[2] for r in ranked[:12]]]
                        pool = list(elite)
                        while len(pool) < 72:
                            first, second = (list(source.choice(elite)[0]), list(source.choice(elite)[1]))
                            for _mutation in range(source.randint(1, 3)):
                                target = first if source.random() < 0.5 else second
                                target[source.randrange(len(target))] = source.choice("0123456789")
                            first[0] = first[0] if first[0] != "0" else "1"
                            second[0] = second[0] if second[0] != "0" else "1"
                            pool.append(("".join(first), "".join(second)))
                entry = {"mul": best_mul}
                entry["div_plain"] = measure(div_lines)[0]
                entry["div_ss02"] = measure(div_lines, "ss02")[0]
                entry["addsub"] = measure(add_lines)[0]
                packed = [" ".join([f"{'9' * 20}{TIMES}{'9' * 20}="] * count) for count in (2, 5, 10, 20)] + \
                         [" ".join([f"{'9' * 20}/{'9' * 20}="] * count) for count in (2, 5, 10, 20)]
                entry["packed"] = measure(packed)[0]
                entry["worst"] = max(entry.values())
                report[f"{version}/{style}"] = {key: [round(value[0], 3), value[1], value[2][:70]] for key, value in entry.items()}
        return report
    except Exception as error:
        raise RuntimeError(f"run_opshare failed: {error}") from error


def run_packed(styles, new_path, scratch):
    """Shape packed lines (K copies of heavy units) on the six real HarfBuzz builds and classify each line.

    Natural max_ops / max_len limits are hit here, with no forced budget. WRONG must be 0.

    Args:
        styles: style names.
        new_path: candidate font directory.
        scratch: scratch directory.
    """
    try:
        import test_hb_versions
        import testlib
        totals = {}
        examples = []
        fontset = lib4.resolve_fontset(new_path)
        for style in styles:
            side = lib4.Side(fontset[style], style)
            oracle = lib4.get_v34_oracle(style, "plain")
            lines = [" " + unit * repeats for unit in PACKED_UNITS for repeats in PACKED_REPEATS
                     if repeats * len(unit) < 6000]
            for version in HB_VERSIONS:
                _reported, shaped, _stderr = test_hb_versions.run_driver(version, fontset[style]["ttf"], lines, scratch)
                for text, (flag, names, clusters) in zip(lines, shaped):
                    seen = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, side.display),
                                                          False)
                    outcome = test_abort_safety.classify(seen, text, oracle)
                    key = f"{style}/{version}/{outcome}"
                    totals[key] = totals.get(key, 0) + 1
                    if outcome == test_abort_safety.OUTCOME_WRONG and len(examples) < MAX_EXAMPLES:
                        examples.append({"style": style, "version": version, "text": text[:120], "seen": seen[:200]})
        return {"totals": totals, "wrong_examples": examples}
    except Exception as error:
        raise RuntimeError(f"run_packed failed: {error}") from error


SPEED_ROUNDS = 151
SPEED_NON_MUL_LIMIT = 3.0
LOREM = "The quick brown fox jumps over the lazy dog 1234567890 times, costing $12.50 each (approx.) - see page 42; "
SPEED_LINES = (
    "129+871=", "1.5+2=", "2+3+4=", "12345678901234567890-987654321=", "-3+5=", "1000/37=", "17/5=", "1000/123=",
    "99999999999999999999/7=", "7/0=", "1/3=", "22/7=", "100+200+300+400=", "9" * 160 + "+1=", "0.1+0.2=",
    "2024-12-23", "555-123-4567=", "hello world", "x" * 400, LOREM * 6, LOREM * 6 + "2+2=",
    "1234567890" * 40, "=" * 200, "1=" * 100, "5+3= " * 40, "17/5= " * 40, "9/3= 8/2= " * 30, "1 + 2 = 3 " * 40,
    "9*9=", "7*5=", "12*34=", "999*999=", "123456789*987654321=", f"{'9' * 20}*{'9' * 20}=", f"{'9' * 20}*9=",
    f"9*{'9' * 20}=", f"1{'0' * 19}*1{'0' * 19}=", f"{'5' * 10}*{'8' * 10}=", "0*0=", f"{'9' * 21}*9=",
    f"{'9' * 21}*{'9' * 21}=", "2*3*4=", "2*3+4=", "12x34=", "12*34=408", "12 * 34=", "9*9= " * 20, "12*34= " * 40,
    LOREM * 3 + "12*34=" + LOREM * 3, "*" * 200, "*=" * 100, "1*" * 100, "1*1=" * 60, "9*" * 100 + "9=",
    ("12345*6789=" + " ") * 30, f"{'9' * 20}*{'9' * 20}= " * 8, "5*5=" + "5+5=" * 50, "5+5=" * 50 + "5*5=",
    "x" * 300 + " 9*9=", "9*9= " + "x" * 300, "".join(f"{number}*{number}= " for number in range(1, 40)),
    "".join(f"{number}+{number}= " for number in range(1, 80)))


def is_mul_line(text):
    """Return True when the line has a multiplication sign.

    Args:
        text: line.
    """
    try:
        return "*" in text or TIMES in text
    except Exception as error:
        raise RuntimeError(f"is_mul_line failed: {error}") from error


def run_speed(styles, new_path, rounds):
    """Time lines on baseline and candidate with interleaved medians; return rows (style, line, base us, cand us, %).

    Args:
        styles: style names.
        new_path: candidate font directory.
        rounds: interleaved rounds per line.
    """
    try:
        import statistics
        import uharfbuzz
        old_set = lib4.resolve_fontset(OLD_PATH)
        new_set = lib4.resolve_fontset(new_path)
        rows = []
        for style in styles:
            fonts = {}
            for label, fontset in (("base", old_set), ("cand", new_set)):
                with open(fontset[style]["ttf"], "rb") as handle:
                    fonts[label] = uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob(handle.read())))
            prefix = prefix_of(style)
            for line in SPEED_LINES:
                text = prefix + line
                samples = {"base": [], "cand": []}
                for _round in range(rounds):
                    for label in ("base", "cand"):
                        buffer = uharfbuzz.Buffer()
                        buffer.add_str(text)
                        buffer.guess_segment_properties()
                        began = time.perf_counter()
                        uharfbuzz.shape(fonts[label], buffer)
                        samples[label].append((time.perf_counter() - began) * 1e6)
                base_us = statistics.median(samples["base"])
                cand_us = statistics.median(samples["cand"])
                rows.append({"style": style, "line": line[:60], "mul": is_mul_line(line), "base_us": round(base_us, 1),
                             "cand_us": round(cand_us, 1), "pct": round(100 * (cand_us / base_us - 1), 1)})
        return rows
    except Exception as error:
        raise RuntimeError(f"run_speed failed: {error}") from error


MIX_UNITS = ("12*34=", "999*999=", "7\u00d78=", "5+5=", "100/8=", "17/5=", "9-4=", "2*3*4=", "x", "hello", "(", ")", "$",
             "1.5+2.5=", "-3+5=", "0*0=", "20*20=", f"{'9' * 20}*{'9' * 20}=", f"{'9' * 21}*9=", "=", "*", "12*34=408",
             "1+1=2", "10/4=", "100\u00f78=", "6\u00f72*3=")
MIX_SEPARATORS = ("", "", " ", " ", "  ", NBSP, ",", ";", "\n", ZWSP, "\u00ad", ZWJ, " x ", " - ", ": ")


def mixed_lines(count, seed):
    """Return lines that glue 2..8 units (products, sums, quotients, prose, noise) with random separators.

    Args:
        count: number of lines.
        seed: random seed.
    """
    try:
        source = random.Random(seed)
        lines = []
        for _index in range(count):
            parts = []
            for _unit in range(source.randint(2, 8)):
                parts.append(source.choice(MIX_UNITS))
                parts.append(source.choice(MIX_SEPARATORS))
            lines.append("".join(parts))
        return lines
    except Exception as error:
        raise RuntimeError(f"mixed_lines failed: {error}") from error


def overflow_lines():
    """Return (text, left, right) for every pair of lengths 1..26 where an operand has more than 20 digits."""
    try:
        source = random.Random(SEED + 4)
        lines = []
        for left_len, right_len in itertools.product(range(1, 27), repeat=2):
            if left_len <= 20 and right_len <= 20:
                continue
            for _round in range(3):
                left = source.choice(("9" * left_len, digits_of(source, left_len), "1" + "0" * (left_len - 1)))
                right = source.choice(("9" * right_len, digits_of(source, right_len), "1" + "0" * (right_len - 1)))
                lines.append((f"{left}{source.choice(OPERATORS)}{right}=", None, None))
        return lines
    except Exception as error:
        raise RuntimeError(f"overflow_lines failed: {error}") from error


KEY_DIV_MISMATCH = "DIV_MISMATCH"
KEY_DIV_INDEP = "DIV_INDEPENDENT"
KEY_NOT_V34 = "NOT_V34_SHORT"
OPERATORS_DIV_SHORT = ("/", "\u00f7")
DIV_OPERATORS = ("/", "\u00f7")
ELLIPSIS = "\u2026"
DIV_TOKENS = ("1", "7", "0", "00", "9999", "12345", "1000", "10000", "/", "/", "\u00f7", "=", "=", "*", "+", "-", "\u2212", ".",
              ",", " ", NBSP, "a", "(", ")", "$", "?", ZWSP, ZWJ, "\u202e", "\u2066", "\u0301", "\u0305", "\u0338", "\ufe0f",
              "\u0661", "\uff11", "\u00b2", "\u2460", "//", "==", "99999999999999999999", "000", "\u2044", "\u2215", "\uff0f")
DIV_SEEDS = ("1/12345=", "100/10000=", "99999999999999999999/1001=", "7/3333=", "1/12345=2/12345=", "-1/12345=",
             "1.5/12345=", "1/12345.5=", "12/1234=5", "1/0000=", "1/12345/6=", "6*7/1234=", "1/1234*7=", "5/37= 1/1234=")


def digits_free(source, length, zero_rate=0.0, leading_zero=False):
    """Return digits of the given length, optionally with a leading zero.

    Args:
        source: random.Random.
        length: digit count.
        zero_rate: probability of a zero.
        leading_zero: allow a leading zero.
    """
    try:
        first = source.choice("0123456789" if leading_zero else "123456789")
        return first + "".join("0" if source.random() < zero_rate else source.choice("0123456789")
                               for _ in range(length - 1))
    except Exception as error:
        raise RuntimeError(f"digits_free failed: {error}") from error


def independent_division(left, right, remainder_form):
    """Return the expected result text of an A / B line of digits only (own arithmetic, not the oracle), or None.

    Rule (D68): integer quotient; remainder 0 -> only the integer; else a point and the fraction truncated to 8
    digits (exact if it ends inside 8, else 8 digits and the ellipsis); no bars for divisors of 4+ digits. ss02: q r rem.

    Args:
        left: dividend digits.
        right: divisor digits.
        remainder_form: True for ss02.
    """
    try:
        dividend, divisor = int(left), int(right)
        if divisor == 0:
            return "E"
        quotient, remainder = divmod(dividend, divisor)
        if remainder == 0:
            return str(quotient)
        if remainder_form:
            return f"{quotient}r{remainder}"
        digits = ""
        for _place in range(8):
            remainder *= 10
            digits += str(remainder // divisor)
            remainder %= divisor
            if remainder == 0:
                return f"{quotient}.{digits}"
        return f"{quotient}.{digits}{ELLIPSIS}"
    except Exception as error:
        raise RuntimeError(f"independent_division failed: {error}") from error


def long_div_lines(count, seed):
    """Return (text, left, right) pure A / B lines with a 4..20-digit divisor and rich operand patterns.

    Args:
        count: random lines on top of the structured ones.
        seed: random seed.
    """
    try:
        source = random.Random(seed)
        lines = []
        for width in range(4, 21):
            divisors = ["9" * width, "1" + "0" * (width - 1), "5" + "0" * (width - 1), "1" + "0" * (width - 2) + "1",
                        "0" * (width - 1) + "7", "0" * width, "0" + "9" * (width - 1), str(2 ** (width * 3))[:width].rjust(width, "1"),
                        digits_free(source, width), digits_free(source, width, 0.5), "1" + "0" * (width - 1)]
            for divisor in divisors:
                value = int(divisor)
                lefts = {"0", "1", "7", str(value), str(max(0, value - 1)), str(value + 1), str(value * 3 + 5), str(value // 2),
                         "9" * 20, "1" + "0" * 19, "1" * 20, digits_free(source, source.randint(1, 20))}
                for left in lefts:
                    if len(left) <= 20:
                        lines.append((f"{left}{source.choice(DIV_OPERATORS)}{divisor}=", left, divisor))
        for _index in range(count):
            left = digits_free(source, source.randint(1, 20), source.choice((0.0, 0.3, 0.7)), source.random() < 0.1)
            right = digits_free(source, source.randint(4, 20), source.choice((0.0, 0.3, 0.7)), source.random() < 0.2)
            lines.append((f"{left}{source.choice(DIV_OPERATORS)}{right}=", left, right))
        for exponent in range(1, 60):
            for base in (2, 5):
                right = str(base ** exponent)
                if 4 <= len(right) <= 20:
                    lines.append((f"1/{right}=", "1", right))
                    lines.append((f"{'9' * 20}/{right}=", "9" * 20, right))
        return lines
    except Exception as error:
        raise RuntimeError(f"long_div_lines failed: {error}") from error


def div_context_lines(count, seed):
    """Return division lines in adversarial contexts (no sentinel prefix): chains, prose, signs, decimals, lookalikes.

    Args:
        count: number of lines.
        seed: random seed.
    """
    try:
        source = random.Random(seed)
        lines = list(DIV_SEEDS)
        for _index in range(count):
            first = digits_free(source, source.randint(1, 20))
            second = digits_free(source, source.randint(1, 8))
            right = digits_free(source, source.choice((1, 2, 3, 4, 4, 5, 8, 12, 19, 20, 21, 22)), source.choice((0.0, 0.5)),
                                source.random() < 0.2)
            operator = source.choice(DIV_OPERATORS)
            kind = source.randint(0, 17)
            glue = source.choice(("", " ", NBSP, ZWSP, ZWJ, "\u00ad", ",", " x "))
            if kind == 0:
                lines.append(f"{first}{operator}{right}={glue}{second}{operator}{right}=")
            elif kind == 1:
                lines.append(f"Result {first}{operator}{right}= and {second}+{second}= done")
            elif kind == 2:
                lines.append(f"{first}{operator}{right}{operator}{second}=")
            elif kind == 3:
                lines.append(f"{first}{operator}{right}={second}")
            elif kind == 4:
                lines.append(f"{first}{operator}{right}={glue}{first}{operator}{right}")
            elif kind == 5:
                lines.append(f"-{first}{operator}{right}= \u2212{first}{operator}{right}=")
            elif kind == 6:
                lines.append(f"{first}.{second}{operator}{right}=")
            elif kind == 7:
                lines.append(f"{first}{operator}{right}.{second}=")
            elif kind == 8:
                lines.append(f"{first}{operator}{right[:2]}{glue}{right[2:]}=")
            elif kind == 9:
                lines.append(f"{first}{operator}{right}={source.choice(('?', '=', '-', '.', '$', '(', '\u0301', '\u0338'))}")
            elif kind == 10:
                lines.append(f"{first}*{second}{operator}{right}=")
            elif kind == 11:
                lines.append(f"{first}{operator}{right}*{second}=")
            elif kind == 12:
                lines.append(f"{source.choice(('\u202e', '\u202b', '\u2067', '\u2066', '\u200f', '\u061c'))}{first}{operator}{right}=")
            elif kind == 13:
                lines.append(f"{first}{source.choice(('\u2044', '\u2215', '\uff0f', '\u29f8', '\u00f7\ufe0f'))}{right}=")
            elif kind == 14:
                lines.append(f"{first}{operator}{source.choice(('\u0661\u0662\u0663\u0664', '\uff11\uff12\uff13\uff14', '\u00b9\u00b2\u00b3\u2074'))}=")
            elif kind == 15:
                lines.append(f"{first}{operator}{right}={glue}{first}{operator}{right}={glue}{first}{operator}{right}=")
            elif kind == 16:
                lines.append(f"{first}{operator}{right[:1]}{glue}{right[1:]}=")
            else:
                lines.append(f"{first}{operator}{right}=?")
        return lines
    except Exception as error:
        raise RuntimeError(f"div_context_lines failed: {error}") from error


def div_fuzz_lines(count, seed):
    """Return token-soup and mutated lines around division syntax (no sentinel prefix).

    Args:
        count: number of lines.
        seed: random seed.
    """
    try:
        source = random.Random(seed)
        lines = []
        for _index in range(count):
            if source.random() < 0.5:
                lines.append("".join(source.choice(DIV_TOKENS) for _ in range(source.randint(3, 20))))
            else:
                line = list(source.choice(DIV_SEEDS))
                for _edit in range(source.randint(1, 3)):
                    spot = source.randint(0, len(line))
                    action = source.choice(("insert", "delete", "replace"))
                    if action == "insert" or not line:
                        line.insert(spot, source.choice(DIV_TOKENS))
                    elif action == "delete":
                        del line[min(spot, len(line) - 1)]
                    else:
                        line[min(spot, len(line) - 1)] = source.choice(DIV_TOKENS)
                lines.append("".join(line))
        return lines
    except Exception as error:
        raise RuntimeError(f"div_fuzz_lines failed: {error}") from error


def judge_div(text, style, feature, pair=None):
    """Judge one line against the long-division oracle (checker), an independent computation and v3.4.

    Args:
        text: full line (prefix included).
        style: style name.
        feature: plain, ss02 or ss01.
        pair: (left, right) digits when the line is exactly prefix + A / B =.
    """
    try:
        old_side, new_side, _oracles = world(style)
        new_sig, new_ids, new_clusters = new_side.run(text, feature)
        old_sig, old_ids, old_clusters = old_side.run(text, feature)
        new_seen = new_side.seen(new_ids, new_clusters, text)
        old_seen = old_side.seen(old_ids, old_clusters, text)
        verdict = {"text": text, "style": style, "feature": feature, "new": new_seen[:200], "old": old_seen[:200],
                   "kinds": []}
        same_as_old = new_sig == old_sig
        if feature != SS01:
            expected = lib4.expected_text(lib4.get_oracles(style, feature), text)
            verdict["expected"] = expected[:200]
            short_expected = lib4.get_v34_oracle(style, feature).render(text)
            long_line = short_expected != expected
            if new_seen != expected and not same_as_old:
                verdict["kinds"].append(KEY_DIV_MISMATCH if new_seen != text else "DIV_NOTHING")
                if new_seen != text and new_seen[:len(text)] == text:
                    verdict["kinds"].append(KEY_WRONG)
            elif new_seen != expected:
                verdict["kinds"].append(KEY_WRONG_SAME)
            if pair is not None and (new_seen != text or expected != text):
                independent = independent_division(pair[0], pair[1], feature == SS02)
                if new_seen != text + independent and expected == text + independent:
                    verdict["kinds"].append(KEY_DIV_INDEP)
                if new_seen == text + independent and expected != new_seen:
                    verdict["kinds"].append("ORACLE_DISAGREES_WITH_INDEPENDENT")
            if not long_line and not same_as_old:
                verdict["kinds"].append(KEY_NOT_V34)
        return verdict
    except Exception as error:
        raise RuntimeError(f"judge_div({text!r}) failed: {error}") from error


_WORLD = {}


def world(style):
    """Return the per-process cached (old side, new side, oracles by ss02 flag) of a style.

    Args:
        style: style name.
    """
    try:
        if style not in _WORLD:
            if "old" not in _WORLD:
                _WORLD["old"] = lib4.resolve_fontset(OLD_PATH)
                _WORLD["new"] = lib4.resolve_fontset(NEW_PATH)
            old_side = lib4.get_side(_WORLD["old"][style], style)
            new_side = lib4.get_side(_WORLD["new"][style], style)
            _WORLD[style] = (old_side, new_side, {False: lib4.get_v34_oracle(style, "plain"),
                                                  True: lib4.get_v34_oracle(style, SS02)})
        return _WORLD[style]
    except Exception as error:
        raise RuntimeError(f"world({style}) failed: {error}") from error


def judge(text, style, feature, product=None):
    """Shape one line on the baseline and the candidate and return a verdict dict.

    Args:
        text: full input line (prefix included).
        style: style name.
        feature: feature name.
        product: (left, right) digit strings when the line is a plain A x B, else None.
    """
    try:
        old_side, new_side, oracles = world(style)
        oracle = oracles[feature == SS02]
        new_sig, new_ids, new_clusters = new_side.run(text, feature)
        old_sig, old_ids, old_clusters = old_side.run(text, feature)
        new_seen = new_side.seen(new_ids, new_clusters, text)
        old_seen = old_side.seen(old_ids, old_clusters, text)
        verdict = {"text": text, "style": style, "feature": feature, "new": new_seen[:200], "old": old_seen[:200],
                   "kinds": []}
        if feature != SS01 and feature in ("plain", SS02):
            new_outcome = test_abort_safety.classify(new_seen, text, oracle)
            old_outcome = test_abort_safety.classify(old_seen, text, oracle)
            verdict["new_outcome"], verdict["old_outcome"] = new_outcome, old_outcome
            verdict["expected"] = oracle.render(text)[:200]
            if new_outcome == test_abort_safety.OUTCOME_WRONG:
                verdict["kinds"].append(KEY_WRONG if new_sig != old_sig else KEY_WRONG_SAME)
            if (new_outcome != test_abort_safety.OUTCOME_CORRECT and old_outcome == test_abort_safety.OUTCOME_CORRECT
                    and new_outcome != test_abort_safety.OUTCOME_WRONG):
                verdict["kinds"].append(KEY_LOST)
            if new_outcome == test_abort_safety.OUTCOME_CORRECT and old_outcome != test_abort_safety.OUTCOME_CORRECT:
                verdict["kinds"].append(KEY_GAINED)
        if product is not None and feature in PRODUCT_FEATURES:
            expected = text + str(int(product[0]) * int(product[1]))
            if new_seen != text and new_seen != expected:
                verdict["kinds"].append(KEY_PRODUCT)
        if new_sig != old_sig and not [kind for kind in verdict["kinds"] if kind != KEY_WRONG_SAME]:
            verdict["kinds"].append(KEY_CHANGED)
        return verdict
    except Exception as error:
        raise RuntimeError(f"judge({text!r}) failed: {error}") from error


def run_task(task):
    """Worker: judge every line of a task and return counters and examples.

    Args:
        task: dict with style, feature, group and lines (list of (text, product or None)).
    """
    try:
        counts = {KEY_LINES: 0, KEY_EQUAL: 0}
        examples = {}
        style, feature = task["style"], task["feature"]
        for text, product in task["lines"]:
            verdict = (judge_div(text, style, feature, product) if task.get("mode") == "div"
                       else judge(text, style, feature, product))
            counts[KEY_LINES] += 1
            if not [kind for kind in verdict["kinds"] if kind != KEY_WRONG_SAME]:
                counts[KEY_EQUAL] += 1
            for kind in verdict["kinds"]:
                counts[kind] = counts.get(kind, 0) + 1
                bucket = examples.setdefault(kind, [])
                if len(bucket) < MAX_EXAMPLES:
                    bucket.append(verdict)
        return {"group": task["group"], "style": style, "feature": feature, "counts": counts, "examples": examples}
    except Exception as error:
        raise RuntimeError(f"run_task({task.get('group')}) failed: {error}") from error


def build_tasks(attack, styles, features, limit):
    """Return the task list of an attack.

    Args:
        attack: attack name.
        styles: style names.
        features: feature names.
        limit: line limit per group (0 = none).
    """
    try:
        tasks = []
        for style in styles:
            prefix = prefix_of(style)
            groups = {}
            if attack in ("products", "all"):
                groups["products"] = [(prefix + text, (left, right)) for text, left, right in product_lines()]
            if attack in ("edge", "all"):
                groups["edge"] = [(prefix + text, None if left is None else (left, right))
                                  for text, left, right in edge_product_lines()]
            if attack in ("syntax", "all"):
                raw = syntax_lines()
                groups["syntax"] = [(prefix + text, None) for text in raw]
                if prefix:
                    groups["syntax"] += [(text, None) for text in raw]
            if attack == "random":
                groups["random"] = [(prefix + text, (left, right)) for text, left, right in
                                    random_lines(RANDOM_COUNT, SEED + 2)]
            if attack == "fuzz":
                raw = fuzz_lines(RANDOM_COUNT, SEED + 3)
                groups["fuzz"] = [(prefix + text, None) for text in raw] + [(text, None) for text in raw[::3]]
            if attack == "divlong":
                groups["divlong"] = [(prefix + text, (left, right)) for text, left, right in
                                     long_div_lines(RANDOM_COUNT, SEED + 7)]
            if attack == "divshort":
                groups["divshort"] = [(f"{prefix}{left}{OPERATORS_DIV_SHORT[(left + right) % 2]}{right}=", None)
                                      for left in range(0, 1000, 3) for right in range(0, 1000)]
            if attack == "divctx":
                raw = div_context_lines(RANDOM_COUNT, SEED + 8)
                groups["divctx"] = [(prefix + text, None) for text in raw] + [(text, None) for text in raw[::4]]
            if attack == "divfuzz":
                raw = div_fuzz_lines(RANDOM_COUNT, SEED + 9)
                groups["divfuzz"] = [(prefix + text, None) for text in raw] + [(text, None) for text in raw[::4]]
            if attack == "mixed":
                raw = mixed_lines(RANDOM_COUNT, SEED + 5)
                groups["mixed"] = [(prefix + text, None) for text in raw] + [(text, None) for text in raw[::4]]
            if attack == "overflow":
                groups["overflow"] = [(prefix + text, None) for text, _left, _right in overflow_lines()]
            if attack == "features":
                groups["features"] = ([(prefix + text, (left, right)) for text, left, right in product_lines()[::7]]
                                      + [(prefix + text, None) for text in syntax_lines()])
            for group, lines in groups.items():
                if limit:
                    lines = lines[:limit]
                for feature in features:
                    for start in range(0, len(lines), CHUNK):
                        tasks.append({"group": group, "style": style, "feature": feature,
                                      "mode": "div" if group.startswith("div") else "mul",
                                      "lines": lines[start:start + CHUNK]})
        return tasks
    except Exception as error:
        raise RuntimeError(f"build_tasks failed: {error}") from error


def init_worker(new_path):
    """Worker initializer: set the candidate font path.

    Args:
        new_path: candidate font directory.
    """
    try:
        global NEW_PATH
        NEW_PATH = new_path
    except Exception as error:
        raise RuntimeError(f"init_worker failed: {error}") from error


def merge(results):
    """Merge worker results by (group, style, feature).

    Args:
        results: list of run_task results.
    """
    try:
        merged = {}
        for result in results:
            key = f"{result['group']}/{result['style']}/{result['feature']}"
            entry = merged.setdefault(key, {"counts": {}, "examples": {}})
            for name, value in result["counts"].items():
                entry["counts"][name] = entry["counts"].get(name, 0) + value
            for kind, items in result["examples"].items():
                bucket = entry["examples"].setdefault(kind, [])
                bucket.extend(items[:max(0, MAX_EXAMPLES - len(bucket))])
        return merged
    except Exception as error:
        raise RuntimeError(f"merge failed: {error}") from error


def main():
    """Run an attack and print the merged counters; write the full JSON to --out."""
    global RANDOM_COUNT
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("attack", choices=("products", "edge", "syntax", "features", "random", "fuzz", "divlong", "divshort", "divctx", "divfuzz", "engdiv", "opshare", "abortdiv", "mixed", "overflow", "directions", "engines", "abort", "packed", "speed", "all"))
        parser.add_argument("--count", type=int, default=RANDOM_COUNT)
        parser.add_argument("--jobs", type=int, default=2)
        parser.add_argument("--styles", default=",".join(STYLES_ALL))
        parser.add_argument("--features", default="plain,ss01,ss02")
        parser.add_argument("--new", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts"))
        parser.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "rt12"))
        parser.add_argument("--limit", type=int, default=0)
        arguments = parser.parse_args()
        RANDOM_COUNT = arguments.count
        jobs = min(arguments.jobs, MAX_JOBS)
        new_path = os.path.abspath(arguments.new)
        os.makedirs(arguments.out, exist_ok=True)
        if arguments.attack == "speed":
            rows = run_speed(arguments.styles.split(","), new_path, SPEED_ROUNDS)
            with open(os.path.join(arguments.out, "rt12_speed.json"), "w", encoding="utf-8") as handle:
                json.dump(rows, handle, indent=1)
            for row in rows:
                flag = ""
                if (not row["mul"] and row["pct"] > SPEED_NON_MUL_LIMIT) or (row["mul"] and row["pct"] > 0):
                    flag = "  <-- OUTLIER"
                print(f"MEASURED {row['style']:8} {row['base_us']:8.1f} {row['cand_us']:8.1f} {row['pct']:+6.1f}% "
                      f"{'x' if row['mul'] else ' '} {row['line']!r}{flag}")
            return
        if arguments.attack == "abortdiv":
            sys.exit(run_abort(arguments.styles, jobs, new_path, os.path.join(arguments.out, "rt12_abortdiv.json"), True))
        if arguments.attack == "abort":
            sys.exit(run_abort(arguments.styles, jobs, new_path, os.path.join(arguments.out, "rt12_abort.json")))
        if arguments.attack == "engines":
            result = run_engines(arguments.styles.split(","), new_path, arguments.out, arguments.count)
            for key in sorted(result["totals"]):
                print(f"MEASURED {key}: {result['totals'][key]}")
            print(result["wrong_examples"])
            return
        if arguments.attack == "opshare":
            report = run_opshare(arguments.styles.split(","), new_path, os.path.join(arguments.out, "opshare"))
            with open(os.path.join(arguments.out, "rt12_opshare.json"), "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1, ensure_ascii=False)
            for key in sorted(report):
                for kind, value in report[key].items():
                    print(f"MEASURED {key:16} {kind:9} {value[0]:8.3f}%  ops {value[1]:8d}  {value[2]!r}")
            return
        if arguments.attack == "engdiv":
            result = run_engdiv(arguments.styles.split(","), new_path, arguments.out, arguments.count)
            for key in sorted(result["totals"]):
                print(f"MEASURED {key}: {result['totals'][key]}")
            print(result["wrong_examples"])
            return
        if arguments.attack == "packed":
            result = run_packed(arguments.styles.split(","), new_path, arguments.out)
            for key in sorted(result["totals"]):
                print(f"MEASURED {key}: {result['totals'][key]}")
            print(result["wrong_examples"])
            return
        if arguments.attack == "directions":
            print(run_directions(arguments.styles.split(","), new_path))
            return
        tasks = build_tasks(arguments.attack, arguments.styles.split(","), arguments.features.split(","), arguments.limit)
        print(f"{len(tasks)} tasks, {sum(len(task['lines']) for task in tasks)} line-shapings, {jobs} jobs", flush=True)
        started = time.time()
        results = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs, initializer=init_worker,
                                                    initargs=(new_path,)) as pool:
            for result in pool.map(run_task, tasks):
                results.append(result)
        merged = merge(results)
        for key in sorted(merged):
            print(f"MEASURED {key}: {merged[key]['counts']}")
        path = os.path.join(arguments.out, f"rt12_{arguments.attack}.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(merged, handle, indent=1, ensure_ascii=False)
        print(f"{time.time() - started:.0f} s; report {path}")
    except Exception as error:
        print(f"main failed: {error}")
        raise


if __name__ == "__main__":
    main()
