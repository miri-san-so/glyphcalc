#!/usr/bin/env python3
"""RT6-B: red team of the v3 multi-digit division prototype (branch v3-div, research/v3-div-v2.md).

Usage:
    export RT6B_FONTS=<dir with K2/ K4/ K8/ builds>   # build_font.py --boundary loose|strict --div-digits K
    export GLYPHCALC_ABORT_PROBES_DIR=<main checkout>/glyphcalc/tests/hb_versions/build/abort/bin
    python3 research/artifacts/rt6b/attack_div.py arith [--count N]   # independent arithmetic, K = 2, 4, 8
    python3 research/artifacts/rt6b/attack_div.py context             # guard matrix: grid vs one-digit
    python3 research/artifacts/rt6b/attack_div.py marks               # marks / ignorables inside A and B
    python3 research/artifacts/rt6b/attack_div.py misread             # hand corpus of slash text
    python3 research/artifacts/rt6b/attack_div.py engines             # six real HarfBuzz versions
    python3 research/artifacts/rt6b/attack_div.py sweep [--versions V] # per-op abort sweep (dense)
    python3 research/artifacts/rt6b/attack_div.py lencap              # max_len sweep and packed lines
    python3 research/artifacts/rt6b/attack_div.py coretext            # macOS CoreText (ctbatch)
    python3 research/artifacts/rt6b/attack_div.py glyphs              # hNull family, post names, LCD build

Every check compares the prototype font ("div") with main's shipped v2.1 font ("main", glyphcalc/fonts) and,
where it can, with an expected result computed here with Python integers (divmod and an own long division for
the one-digit decimal), not with testlib.Oracle. The engine checks also use test_abort_engines.Judge (the
D51 classifier on testlib.Oracle, which the prototype extended) so that pending forms are judged the same way
as in the shipped suites. Raw results go to research/artifacts/rt6b/results/.

Nothing here changes glyphcalc/src or glyphcalc/tests.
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

SCRATCH_DEFAULT = "/private/tmp/claude-501/s/017868631822/scratchpad/rt6b"
SCRATCH = os.environ.get("RT6B_SCRATCH", SCRATCH_DEFAULT)
FONTS = os.environ.get("RT6B_FONTS", SCRATCH_DEFAULT)
MAIN_PROBES = "/Users/miri/Desktop/apps/font-calculator/glyphcalc/tests/hb_versions/build/abort/bin"
RESULTS = os.path.join(HERE, "results")

REGULAR = constants.STYLE_REGULAR
STRICT = constants.STYLE_STRICT
STYLES = (REGULAR, STRICT)
K_VALUES = (2, 4, 8)
ALL_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
SWEEP_VERSIONS = "2.6.4,14.2.1,15.2.0"
MAX_A = constants.DEFAULT_MAX_DIGITS
DEFAULT_K = int(os.environ.get("RT6B_K", "4"))
WORK_LABEL = "div" if DEFAULT_K == 4 else f"div{DEFAULT_K}"

SLASH = "/"
DIVIDE = "\u00f7"
EQUAL = "="
SPACE = " "
PLUS = "+"
TIMES = "\u00d7"
REMAINDER = constants.DISPLAY_REMAINDER
ERROR = constants.DISPLAY_ERROR
OVERLINE = constants.CHAR_COMBINING_OVERLINE
BLOCK = constants.DISPLAY_PENDING
SS01 = "ss01"
SS02 = constants.REMAINDER_FORM_FEATURE_TAG
FEATURES_SS02 = {SS02: True}
FEATURES_SS01 = {SS01: True}
DIGITS = "0123456789"
KDIV_LOOKUPS = ("KDIV_COPY", "KDIV_EXPAND", "KDIV_FILL_B", "KDIV_CASCADE", "KDIV_QREAD", "KDIV_RREAD")
DENSE_LOOKUPS = KDIV_LOOKUPS + (constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL)
OUTCOMES = test_abort_safety.OUTCOMES
OUTCOME_CORRECT = test_abort_safety.OUTCOME_CORRECT
OUTCOME_WRONG = test_abort_safety.OUTCOME_WRONG
OUTCOME_PENDING = test_abort_safety.OUTCOME_PENDING
EXAMPLES_KEPT = 40
EXPRESSION_PATTERN = re.compile(r"(?P<left>\d+)(?P<op>[/\u00f7])(?P<right>\d+)=")

# Marks, joiners and ignorables put inside operands (RT6-A list plus a few more).
INSERTS = {
    "acute": "\u0301", "diaeresis": "\u0308", "keycap": "\u20e3", "macron": "\u0304", "zwj": "\u200d",
    "zwnj": "\u200c", "wj": "\u2060", "shy": "\u00ad", "cgj": "\u034f", "vs15": "\ufe0e", "vs16": "\ufe0f",
    "lrm": "\u200e", "rlm": "\u200f", "zwsp": "\u200b", "nbsp": "\u00a0", "nnbsp": "\u202f", "thin": "\u2009",
    "bom": "\ufeff", "alm": "\u061c", "overline": "\u0305", "dot_above": "\u0307", "comb_low_line": "\u0332",
}


# --------------------------------------------------------------------------------------------- paths and io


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


def div_paths(style, div_digits=None):
    """Return {"ttf", "display_map"} of a prototype build.

    Args:
        style: REGULAR or STRICT.
        div_digits: K of the build (default: RT6B_K, else 4).
    """
    try:
        div_digits = div_digits or DEFAULT_K
        base = os.path.join(FONTS, f"K{div_digits}", f"GlyphCalcDiv-{style}")
        return {"ttf": base + ".ttf", "display_map": base + ".display.json"}
    except Exception as error:
        raise RuntimeError(f"div_paths({style}) failed: {error}") from error


def main_paths(style):
    """Return {"ttf", "display_map"} of main's shipped v2.1 font (this branch's glyphcalc/fonts are v2.1).

    Args:
        style: REGULAR or STRICT.
    """
    try:
        return {"ttf": os.path.join(REPO, "glyphcalc", "fonts", f"GlyphCalc-{style}.ttf"),
                "display_map": os.path.join(REPO, "glyphcalc", "build", f"GlyphCalc-{style}.display.json")}
    except Exception as error:
        raise RuntimeError(f"main_paths({style}) failed: {error}") from error


def probes_dir():
    """Return the probe binary directory."""
    try:
        return os.environ.get(test_abort_engines.PROBE_DIR_ENV, MAIN_PROBES)
    except Exception as error:
        raise RuntimeError(f"probes_dir failed: {error}") from error


def write_json(name, payload):
    """Write a result file and return its path.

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


def style_prefix(style):
    """Return the start marker a line needs in a style (Strict: a leading space).

    Args:
        style: REGULAR or STRICT.
    """
    try:
        return SPACE if style == STRICT else ""
    except Exception as error:
        raise RuntimeError(f"style_prefix failed: {error}") from error


# --------------------------------------------------------------------------------------------- shaping


class Font:
    """One font: uharfbuzz shaper plus display map."""

    def __init__(self, paths):
        """Load a font.

        Args:
            paths: {"ttf", "display_map"}.
        """
        try:
            self.paths = paths
            _widths, self.display_map = testlib.load_display_map(paths["display_map"])
            self.shaper = testlib.HarfBuzzShaper(paths["ttf"])
        except Exception as error:
            raise RuntimeError(f"Font({paths}) failed: {error}") from error

    def seen(self, text, features=None):
        """Return (visible text, succeeded) of one shaping.

        Args:
            text: input line.
            features: feature dict or None.
        """
        try:
            names, clusters, succeeded = self.shaper.shape_full(text, features)
            decoded = testlib.decode_glyphs(names, clusters, text, self.display_map)
            return test_abort_safety.visible_text(decoded, False), succeeded
        except Exception as error:
            raise RuntimeError(f"Font.seen({text[:40]!r}) failed: {error}") from error


# --------------------------------------------------------------------------------------------- independent arithmetic


def own_decimal(left_value, right_value):
    """Return the exact decimal of left/right (one-digit right) in the D55 form, computed by long division here.

    The repeating digits carry U+0305 after each digit; no trailing point; minimal repetend and pre-period.

    Args:
        left_value: dividend (>= 0).
        right_value: divisor (1..9).
    """
    try:
        quotient, remainder = divmod(left_value, right_value)
        digits, seen_at = [], {}
        while remainder and remainder not in seen_at:
            seen_at[remainder] = len(digits)
            remainder *= 10
            digits.append(str(remainder // right_value))
            remainder %= right_value
        if not digits:
            return str(quotient)
        if not remainder:
            return f"{quotient}.{''.join(digits)}"
        start = seen_at[remainder]
        plain = "".join(digits[:start])
        barred = "".join(digit + OVERLINE for digit in digits[start:])
        return f"{quotient}.{plain}{barred}"
    except Exception as error:
        raise RuntimeError(f"own_decimal({left_value}, {right_value}) failed: {error}") from error


def own_result(left_text, right_text, remainder_form):
    """Return what a division must show, computed here (not with testlib).

    Args:
        left_text: digits of A.
        right_text: digits of B.
        remainder_form: True under ss02 (every division in the remainder form).
    """
    try:
        left_value, right_value = int(left_text), int(right_text)
        if right_value == 0:
            return ERROR
        if len(right_text) == 1 and not remainder_form:
            return own_decimal(left_value, right_value)
        quotient, remainder = divmod(left_value, right_value)
        return str(quotient) + (f"{REMAINDER}{remainder}" if remainder else "")
    except Exception as error:
        raise RuntimeError(f"own_result({left_text}, {right_text}) failed: {error}") from error


def expected_line(text, remainder_form, div_digits):
    """Return the line a correct font shows for a line built only of `A/B=` pieces separated by spaces.

    Each piece computes when |A| <= 20 and 1 <= |B| <= K; an optional leading space per piece is allowed.

    Args:
        text: input line (pieces of the form A/B= or A÷B=, separated by single spaces).
        remainder_form: ss02 on.
        div_digits: K.
    """
    try:
        pieces = []
        for piece in text.split(SPACE):
            match = EXPRESSION_PATTERN.fullmatch(piece)
            if match and len(match["left"]) <= MAX_A and 1 <= len(match["right"]) <= div_digits:
                piece += own_result(match["left"], match["right"], remainder_form)
            pieces.append(piece)
        return SPACE.join(pieces)
    except Exception as error:
        raise RuntimeError(f"expected_line({text[:40]!r}) failed: {error}") from error


def number_text(random_source, length, leading_zero_ok=True):
    """Return a random digit string of a length, biased to nines, zeros and powers of ten.

    Args:
        random_source: random.Random.
        length: number of digits.
        leading_zero_ok: allow a leading zero.
    """
    try:
        roll = random_source.random()
        if roll < 0.08:
            return "9" * length
        if roll < 0.14:
            return "1" + "0" * (length - 1)
        if roll < 0.18:
            return "0" * length
        if roll < 0.24 and length > 1:
            zeros = random_source.randint(1, length - 1)
            return "0" * zeros + "".join(random_source.choice(DIGITS) for _index in range(length - zeros))
        first = random_source.choice(DIGITS if leading_zero_ok else DIGITS[1:])
        return (first + "".join(random_source.choice(DIGITS) for _index in range(length - 1)))[:length]
    except Exception as error:
        raise RuntimeError(f"number_text failed: {error}") from error


def edge_pieces(div_digits):
    """Return hand-picked division pieces for a K (edges of the brief, section 2).

    Args:
        div_digits: K.
    """
    try:
        pieces = []
        top = "9" * div_digits
        for right in ("00", "0" * div_digits, "0" * (div_digits + 1), "01", "0" * (div_digits - 1) + "1",
                      "10", "1" + "0" * (div_digits - 1), top, top[:-1] + "8", "11", "007", "07"):
            for left in ("0", "00", "1", "5", "9", "10", "99", "100", "1000", "10001", "1000000", "9" * 20,
                         "1" + "0" * 19, "0" * 20, "0" * 19 + "1", "12345678901234567890", "9" * 21, "1" * 21,
                         "1" + "0" * div_digits, "1" + "0" * (2 * div_digits), top, top + "0", top + "1",
                         "1" + "0" * div_digits + "1", "10" * 10):
                pieces.append(f"{left}/{right}=")
        # Remainders with inner zeros and leading zeros (hNull): A = q*B + r with r = 1, 10, 100, 101, 1001
        for right_value in (999, 1000, 1001, 9999, 1234, 10, 99, 101, 10 ** (div_digits - 1), 10 ** div_digits - 1):
            if len(str(right_value)) > div_digits or len(str(right_value)) < 2:
                continue
            for remainder in (0, 1, 10, 100, 101, 1001, 10 ** (div_digits - 1), right_value - 1):
                if remainder >= right_value:
                    continue
                for quotient in (0, 1, 10, 100, 1001, 10 ** 15, 99999999999999999):
                    left_value = quotient * right_value + remainder
                    if len(str(left_value)) <= MAX_A:
                        pieces.append(f"{left_value}/{right_value}=")
        return sorted(set(pieces))
    except Exception as error:
        raise RuntimeError(f"edge_pieces({div_digits}) failed: {error}") from error


def random_pieces(random_source, div_digits, count):
    """Return random division pieces: |A| 1..21, |B| 1..K+1, both division signs.

    Args:
        random_source: random.Random.
        div_digits: K.
        count: number of pieces.
    """
    try:
        pieces = []
        for _index in range(count):
            left_length = random_source.choice([random_source.randint(1, MAX_A)] * 6 + [MAX_A, MAX_A + 1])
            right_length = random_source.choice([random_source.randint(1, div_digits)] * 6
                                                + [1, div_digits, div_digits + 1])
            sign = DIVIDE if random_source.random() < 0.2 else SLASH
            pieces.append(f"{number_text(random_source, left_length)}{sign}{number_text(random_source, right_length)}=")
        return pieces
    except Exception as error:
        raise RuntimeError(f"random_pieces failed: {error}") from error


def judge_pieces(text, seen, remainder_form):
    """Return (wrong numbers, computed pieces) of a line of space-separated `A/B=` pieces: every piece that shows
    something after its '=' must show exactly the own arithmetic's result.

    Args:
        text: input line.
        seen: what the font shows.
        remainder_form: ss02 on.
    """
    try:
        pieces, shown = text.split(SPACE), seen.split(SPACE)
        if len(pieces) != len(shown):
            return [{"piece": text, "shown": seen, "why": "segment count"}], 0
        wrong, computed = [], 0
        for piece, segment in zip(pieces, shown):
            if segment == piece:
                continue
            match = EXPRESSION_PATTERN.fullmatch(piece)
            if match is None or not segment.startswith(piece):
                wrong.append({"piece": piece, "shown": segment})
                continue
            computed += 1
            if segment[len(piece):] != own_result(match["left"], match["right"], remainder_form):
                wrong.append({"piece": piece, "shown": segment})
        return wrong, computed
    except Exception as error:
        raise RuntimeError(f"judge_pieces failed: {error}") from error


def arith_task(task):
    """Worker: shape one chunk of lines with one prototype font. Every shown result is checked against the own
    arithmetic (WRONG numbers); whether a piece computes is checked against testlib.Oracle (the D36 / F8 policy
    that a non-expression after `= ` hides the result before it is the Oracle's, not modelled here).

    Args:
        task: (style, K, features name, lines).
    """
    try:
        style, div_digits, feature_name, lines = task
        paths = div_paths(style, div_digits)
        font = Font(paths)
        widths, _display = testlib.load_display_map(paths["display_map"])
        oracle = testlib.build_oracle_pattern(widths, test_harfbuzz.STYLE_BOUNDARY[style])
        if feature_name == SS02:
            oracle = test_abort_safety.remainder_form_oracle(oracle)
        features = {feature_name: True} if feature_name else None
        remainder_form = feature_name == SS02
        result = {"style": style, "K": div_digits, "features": feature_name, "cases": 0, "computed_pieces": 0,
                  "wrong_lines": 0, "policy_differs": 0, "aborts": 0, "failures": [], "policy": []}
        for text in lines:
            seen, succeeded = font.seen(text, features)
            wrong, computed = judge_pieces(text, seen, remainder_form)
            result["cases"] += 1
            result["computed_pieces"] += computed
            result["aborts"] += int(not succeeded)
            if wrong:
                result["wrong_lines"] += 1
                if len(result["failures"]) < EXAMPLES_KEPT:
                    result["failures"].append({"input": text, "seen": seen, "wrong": wrong})
            if seen != oracle.render(text):
                result["policy_differs"] += 1
                if len(result["policy"]) < EXAMPLES_KEPT:
                    result["policy"].append({"input": text, "seen": seen, "oracle": oracle.render(text)})
        return result
    except Exception as error:
        raise RuntimeError(f"arith_task failed: {error}") from error


def beads_to_digits(text):
    """Return the text unchanged: under ss01 the display map already decodes beads as their digits.

    Args:
        text: decoded text.
    """
    try:
        return text
    except Exception as error:
        raise RuntimeError(f"beads_to_digits failed: {error}") from error


def arith_lines(style, div_digits, count, seed):
    """Return the arithmetic corpus of one style and K: edges, random single pieces, packed lines.

    Args:
        style: REGULAR or STRICT.
        div_digits: K.
        count: random pieces.
        seed: random seed.
    """
    try:
        random_source = random.Random(seed + div_digits)
        prefix = style_prefix(style)
        single = edge_pieces(div_digits) + random_pieces(random_source, div_digits, count)
        lines = [prefix + piece for piece in single]
        # Several divisions per line (one-digit and multi-digit mixed), always space separated.
        for _index in range(max(200, count // 10)):
            pieces = random_pieces(random_source, div_digits, random_source.randint(2, 6))
            lines.append(prefix + SPACE.join(pieces))
        return lines
    except Exception as error:
        raise RuntimeError(f"arith_lines failed: {error}") from error


def check_arith(arguments):
    """Independent arithmetic on uharfbuzz: every K, both styles, plain, ss02 and ss01.

    Args:
        arguments: parsed arguments (count, seed, jobs).
    """
    try:
        tasks = []
        for div_digits in K_VALUES:
            for style in STYLES:
                lines = arith_lines(style, div_digits, arguments.count, arguments.seed)
                for feature_name in ("", SS02, SS01):
                    chosen = lines if feature_name != SS01 else lines[::4]
                    for start in range(0, len(chosen), 500):
                        tasks.append((style, div_digits, feature_name, chosen[start:start + 500]))
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            chunks = list(pool.map(arith_task, tasks))
        merged = {}
        for chunk in chunks:
            key = f"K{chunk['K']} {chunk['style']} {chunk['features'] or 'plain'}"
            entry = merged.setdefault(key, {"cases": 0, "computed_pieces": 0, "wrong_lines": 0, "policy_differs": 0,
                                            "aborts": 0, "failures": [], "policy": []})
            for field in ("cases", "computed_pieces", "wrong_lines", "policy_differs", "aborts"):
                entry[field] += chunk[field]
            entry["failures"] = (entry["failures"] + chunk["failures"])[:EXAMPLES_KEPT]
            entry["policy"] = (entry["policy"] + chunk["policy"])[:EXAMPLES_KEPT]
        for key, entry in sorted(merged.items()):
            print(f"[arith {key:22s}] {entry['cases']} lines, {entry['computed_pieces']} results shown, "
                  f"WRONG lines {entry['wrong_lines']}, differs from testlib.Oracle {entry['policy_differs']}, "
                  f"aborts {entry['aborts']}")
            for failure in entry["failures"][:5] + entry["policy"][:3]:
                print("    ", failure)
        print("report ->", write_json("arith.json", merged))
        return merged
    except Exception as error:
        raise RuntimeError(f"check_arith failed: {error}") from error


# --------------------------------------------------------------------------------------------- context matrix

LEFT_CONTEXTS = [
    "", " ", "  ", "a", "ab", "abc ", "Total ", "Total: ", "x=", "= ", "=", "1 ", "1", "12 ", "1.", ".", ",", "1,",
    "(", ")", "[", "$", "€", "%", "#", "@", "&", "_", "-", " -", "+", "*", "/", "\\", "|", ":", ";", "?", "!", "'",
    "\"", "<", ">", "~", "^", "`", "{", "}", "2+2= ", "1+1=2 ", "22/7= ", "17/5=3.4 ", "r", "r1", "E", "v", "v1.",
    "http://x.com/", "a/b/", "2024/", "12/", "1/", "/", "÷", "×", "x", "0x", "e", "1e", "\t", "\u00a0", "\u2009",
    "\u3000", "ａ", "α", "ж", "字", "→", "½", "²", "₁", "٣", "１", "−", "–", "—", "·", "…", "“", "«", "'s ",
    "5 = ", "= 5 ", "(-2) ", "page ", "No.", "#1 ", "\u200b", "\u200d", "\u2060", "\ufeff",
]
RIGHT_CONTEXTS = [
    "", " ", "  ", "x", "a", "abc", " abc", " four", "?", "!", ".", ",", ";", ":", ")", "(", "]", "$", "%", "-",
    "-1", "+", "+1", "=", "==", "/", "/2", "÷", "×", "*", "r", "r1", "E", "1", "0", "01", " 1", "  1", " (1)",
    "(4)", "[4]", "4", "-4", " -4", ".5", " .5", "$4", " $4", "€4", "\t", "\t1", "\u00a0", "\u00a01", "\u2009",
    "\u20091", "\u3000", "１", "٣", "²", "½", "−4", "–4", "...", "…", "'", "\"", "'s", " 2+2=", " 22/7=",
    " 1000/37=", "\u200b", "\u200b1", "\u200d1", "\u2060", "\u20601", "\u00ad1", "ａ", "α", "ж", "字", "→",
    " =", "= ", "=1", "r 1", " r1", "e5", "%1",
]
CONTEXT_PAIRS = [("1000", "37", "7"), ("84", "12", "4"), ("1", "10", "5"), ("5", "00", "0"), ("12", "25", "5"),
                 ("3", "16", "8")]


def piece_state(seen, left, piece, result):
    """Return "computes", "silent" or "other" for the division piece that follows `left` in a shaped line.

    Args:
        seen: visible text of the line.
        left: left context.
        piece: the division text `A/B=`.
        result: the result it must show.
    """
    try:
        head = left + piece
        if not seen.startswith(head):
            return "other"
        if seen[len(head):].startswith(result):
            return "computes"
        return "silent"
    except Exception as error:
        raise RuntimeError(f"piece_state failed: {error}") from error


def context_task(task):
    """Worker: one style; for every left x right context, compare the grid division (div font) with a one-digit
    division in the same context (main font): does the grid compute exactly where a one-digit division does?

    "other" means the text before the result changed (a neighbour's result or a guard), checked by hand.

    Args:
        task: (style, left contexts).
    """
    try:
        style, lefts = task
        div_font, main_font = Font(div_paths(style)), Font(main_paths(style))
        result = {"style": style, "cases": 0, "grid_only": [], "onedigit_only": [], "other": [],
                  "div_vs_main_onedigit": [], "both": 0, "neither": 0}
        for left in lefts:
            for right in RIGHT_CONTEXTS:
                for left_digits, grid_divisor, one_divisor in CONTEXT_PAIRS:
                    grid_piece, one_piece = f"{left_digits}/{grid_divisor}=", f"{left_digits}/{one_divisor}="
                    grid_text, one_text = left + grid_piece + right, left + one_piece + right
                    grid_seen, _ok = div_font.seen(grid_text)
                    one_seen, _ok = main_font.seen(one_text)
                    one_div_seen, _ok = div_font.seen(one_text)
                    result["cases"] += 1
                    if one_div_seen != one_seen and "=" not in right:
                        if len(result["div_vs_main_onedigit"]) < EXAMPLES_KEPT:
                            result["div_vs_main_onedigit"].append({"input": one_text, "div": one_div_seen,
                                                                   "main": one_seen})
                    grid_state = piece_state(grid_seen, left, grid_piece, own_result(left_digits, grid_divisor, False))
                    one_state = piece_state(one_seen, left, one_piece, own_result(left_digits, one_divisor, False))
                    row = {"input": grid_text, "seen": grid_seen, "one_digit": one_text, "one_seen": one_seen}
                    if "other" in (grid_state, one_state):
                        result["other"].append(row)
                    elif grid_state == one_state == "computes":
                        result["both"] += 1
                    elif grid_state == one_state:
                        result["neither"] += 1
                    elif grid_state == "computes":
                        result["grid_only"].append(row)
                    else:
                        result["onedigit_only"].append(row)
        return result
    except Exception as error:
        raise RuntimeError(f"context_task failed: {error}") from error


def check_context(arguments):
    """Guard matrix: LEFT x RIGHT x 6 divisions, Regular and Strict.

    Args:
        arguments: parsed arguments (jobs).
    """
    try:
        tasks = []
        for style in STYLES:
            for start in range(0, len(LEFT_CONTEXTS), 12):
                tasks.append((style, LEFT_CONTEXTS[start:start + 12]))
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            chunks = list(pool.map(context_task, tasks))
        report = {}
        for chunk in chunks:
            entry = report.setdefault(chunk["style"], {"cases": 0, "both": 0, "neither": 0, "grid_only": [],
                                                       "onedigit_only": [], "other": [], "div_vs_main_onedigit": []})
            for field in ("cases", "both", "neither"):
                entry[field] += chunk[field]
            for field in ("grid_only", "onedigit_only", "other", "div_vs_main_onedigit"):
                entry[field] += chunk[field]
        for style, entry in report.items():
            print(f"[context {style}] {entry['cases']} pairs: both compute {entry['both']}, neither {entry['neither']}, "
                  f"grid only {len(entry['grid_only'])}, one-digit only {len(entry['onedigit_only'])}, "
                  f"other {len(entry['other'])}, one-digit div != main {len(entry['div_vs_main_onedigit'])}")
            for field in ("grid_only", "onedigit_only", "div_vs_main_onedigit"):
                for example in entry[field][:12]:
                    print(f"    {field}", example)
        print("report ->", write_json("context.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_context failed: {error}") from error


# --------------------------------------------------------------------------------------------- marks inside operands

MARK_LINES = ["1000/37=", "10001/1000=", "12345678901234567890/77=", "100/007=", "84/12=", "1/10=",
              "99999999999999999999/9999=", "5/00="]


def marks_task(task):
    """Worker: insert one character at every position of the mark lines; check the shown result.

    A shown result must be the arithmetic of the line with the inserted character removed (if the engine skips
    it), and the grid line must behave like main's one-digit line with the same insertion (computes or not).

    Args:
        task: (style, insert name, character).
    """
    try:
        style, insert_name, character = task
        div_font, main_font = Font(div_paths(style)), Font(main_paths(style))
        prefix = style_prefix(style)
        result = {"style": style, "insert": insert_name, "cases": 0, "computed": 0, "suspicious": [],
                  "grid_vs_onedigit": []}
        for body in MARK_LINES:
            match = EXPRESSION_PATTERN.fullmatch(body)
            one_body = f"{match['left']}/{match['right'][-1] if match['right'][-1] != '0' else '7'}="
            for position in range(1, len(body)):
                text = prefix + body[:position] + character + body[position:]
                seen, _ok = div_font.seen(text)
                result["cases"] += 1
                if seen == text:
                    continue
                result["computed"] += 1
                clean = prefix + body
                correct = own_result(match["left"], match["right"], False)
                shown = seen[len(text):] if seen.startswith(text) else None
                if shown != correct:
                    result["suspicious"].append({"input": text, "seen": seen, "correct": correct})
            # Compare with main for the one-digit line at the same operand positions inside A.
            for position in range(1, len(match["left"]) + 1):
                grid_text = prefix + body[:position] + character + body[position:]
                one_text = prefix + one_body[:position] + character + one_body[position:]
                grid_computes = div_font.seen(grid_text)[0] != grid_text
                one_computes = main_font.seen(one_text)[0] != one_text
                if grid_computes != one_computes:
                    result["grid_vs_onedigit"].append({"grid": grid_text, "grid_computes": grid_computes,
                                                       "one": one_text, "one_computes": one_computes})
        return result
    except Exception as error:
        raise RuntimeError(f"marks_task failed: {error}") from error


def check_marks(arguments):
    """Marks and ignorables at every position of the grid lines, Regular and Strict.

    Args:
        arguments: parsed arguments (jobs).
    """
    try:
        tasks = [(style, name, character) for style in STYLES for name, character in INSERTS.items()]
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            chunks = list(pool.map(marks_task, tasks))
        total = {"cases": 0, "computed": 0, "suspicious": 0, "grid_vs_onedigit": 0}
        for chunk in chunks:
            total["cases"] += chunk["cases"]
            total["computed"] += chunk["computed"]
            total["suspicious"] += len(chunk["suspicious"])
            total["grid_vs_onedigit"] += len(chunk["grid_vs_onedigit"])
            if chunk["suspicious"] or chunk["grid_vs_onedigit"]:
                print(f"[marks {chunk['style']} {chunk['insert']}] computed {chunk['computed']}/{chunk['cases']}, "
                      f"suspicious {len(chunk['suspicious'])}, grid != one-digit {len(chunk['grid_vs_onedigit'])}")
                for example in chunk["suspicious"][:3] + chunk["grid_vs_onedigit"][:3]:
                    print("    ", example)
        print("[marks total]", total)
        print("report ->", write_json("marks.json", {"total": total, "chunks": chunks}))
        return chunks
    except Exception as error:
        raise RuntimeError(f"check_marks failed: {error}") from error


# --------------------------------------------------------------------------------------------- misread corpus

MISREAD_LINES = [
    # dates
    "12/25=", "12/25= Christmas", "12/25=Christmas", "On 12/25= we eat", "10/31=", "31/12=", "2024/12/24=",
    "24/12/2024 =", "24/12/2024=", "12/24/2024=", "1/1/2025=", "due 03/15=", "Q3/24=", "FY24/25=",
    # fractions in prose
    "3/16=", "3/16= inch", "1/100=", "1/100=0.01", "1/100= 0.01", "add 3/16= of an inch", "1/16=.0625",
    "5/8=0.625", "15/16=", "1/64=", "99/100=", "a 1/12= share",
    # ratios, urls, paths, versions
    "a/b/12/34=", "16/10=", "ratio 16/10=", "ratio=16/10=", "?id=12/34=", "http://x.com/12/34=", "/usr/12/34=",
    "src/v12/34=", "C:/12/34=", "v1.2/10=", "1.2/10=", "1.10/12=", "py3.12/14=", "10.0.0.1/24=", "192.168.1.0/24=",
    "fd00::/64=", "1/24=", "/24=", "x/24=", "2/24=",
    # scores and records
    "21/7=3 wins", "21/7= 3 wins", "21/07=3 wins", "12/34=won", "12/34= won", "8/10= good", "7/10=pass",
    "100/25=4", "100/25=(4)", "100/25= 4", "100/25=  4", "100/25=[4]", "100/25=4.0", "100/25=$4", "100/25= $4",
    "100/25=-4", "100/25= -4", "100/25=+4", "100/25=r4", "100/25=E", "100/25=4r0", "100/25= four", "100/25=?",
    "100/25=…", "100/25=４", "100/25= ４", "100/25=٤", "100/25=\u00a04", "100/25=\u20094", "100/25=\u200b4",
    "100/25=\u20604", "100/25=\u00ad4",
    # slash next to letters or digits in words
    "and/or 12/34=", "w/12/34=", "km/h 12/34=", "12km/34=", "12/34km=", "A12/34=", "12/34a=", "12/3a4=", "1a2/34=",
    "x12/34=", "12x/34=", "12/x34=", "#12/34=", "@12/34=", "№12/34=", "12°/34=", "12'/34=", "12\"/34=",
    "12%/34=", "12/34%=", "$12/34=", "12/$34=", "€12/34=", "12,000/34=", "12.000/34=", "12 000/34=",
    "12\u00a0000/34=", "12\u2009000/34=", "12_000/34=", "1_000/25=", "12:00/30=", "1e3/25=", "0x10/16=",
    "0b10/10=", "12/0x10=", "12/1e2=",
    # full-width and look-alike operators, look-alike equals
    "1000／37=", "1000⁄37=", "1000∕37=", "1000÷37=", "1000÷37＝", "1000/37＝", "1000/37⩵", "1000/37≡",
    "1000/37:=", "1000/37=:", "１０００/３７=", "1000/３７=", "٣/٣٣=", "1000÷÷37=", "1000//37=", "1000/÷37=",
    "1000/ 37=", "1000 /37=", "1000/37 =",
    # signs and chains
    "-1000/37=", " -1000/37=", "−1000/37=", " −1000/37=", "(-1000)/37=", "1000/-37=", "1000/(37)=", "(1000)/37=",
    "1000/37+1=", "1+1000/37=", "1000/37-1=", "2*1000/37=", "1000/37*2=", "2×1000/37=", "1000/37×2=",
    "1000/37/2=", "2/1000/37=", "1000/37=27r1", "1000/37=27", "1000/37= 27", "1000/37=27.0", "1000/37= 27r1",
    "1000/37==", "1000/37==27", "12/34=56/78=", "12/34= 56/78=", "12/3=45/6=", "12/3= 45/6=",
    # strict prose equality
    "5 = 1000/37=", "5 =1000/37=", "x = 1000/37=", "y=1000/37=", "=1000/37=", " =1000/37=", "a=1000/37=",
    # arrows, comparisons, code
    "1000/37=>", "1000/37=>27", "12/34=>x", "1000/37=<", "1000/37=!", "if (n/10==1)", "n/10=", "x/=10", "a/=12;",
    "y=n/10;", "$((100/25))=", "=100/25", "=100/25=", "100/25=4 ✓", "100/25 = 4", "f(12/34=)", "[12/34=]",
    "\"12/34=\"", "'12/34='", "12/34=\n", "<12/34=>", "#12/34=", "12/34=#",
]


def check_misread(arguments):
    """Shape the misread corpus with main and the prototype (Regular and Strict, K = 2, 4, 8); list what computes.

    Args:
        arguments: parsed arguments.
    """
    try:
        report = {}
        for style in STYLES:
            main_font = Font(main_paths(style))
            div_fonts = {div_digits: Font(div_paths(style, div_digits)) for div_digits in K_VALUES}
            rows = []
            for text in MISREAD_LINES:
                row = {"input": text, "main": main_font.seen(text)[0]}
                for div_digits, font in div_fonts.items():
                    row[f"K{div_digits}"] = font.seen(text)[0]
                row["computes"] = any(row[key] != text for key in row if key != "input")
                rows.append(row)
                if row["computes"]:
                    print(f"[misread {style}] {text!r:28} main {row['main']!r:34} K4 {row['K4']!r}"
                          + ("" if row["K2"] == row["K4"] == row["K8"] else f"  K2 {row['K2']!r} K8 {row['K8']!r}"))
            report[style] = rows
            print(f"[misread {style}] {len(rows)} lines, computes in some font: {sum(row['computes'] for row in rows)}")
        print("report ->", write_json("misread.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_misread failed: {error}") from error


# --------------------------------------------------------------------------------------------- probes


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


def engine_corpus(style, count, seed):
    """Return {group: lines} for the default-budget engine check.

    Args:
        style: REGULAR or STRICT.
        count: random pieces.
        seed: seed.
    """
    try:
        random_source = random.Random(seed)
        prefix = style_prefix(style)
        groups = {
            "edges": [prefix + piece for piece in edge_pieces(4)],
            "random": [prefix + piece for piece in random_pieces(random_source, 4, count)],
            "multi": [prefix + SPACE.join(random_pieces(random_source, 4, random_source.randint(2, 8)))
                      for _index in range(count // 5)],
            "misread": list(MISREAD_LINES),
            "marks": [prefix + body[:position] + character + body[position:]
                      for body in MARK_LINES[:4] for character in INSERTS.values()
                      for position in range(1, len(body), 3)],
        }
        return groups
    except Exception as error:
        raise RuntimeError(f"engine_corpus failed: {error}") from error


def engines_task(task):
    """Worker: one version and style at default budgets; prototype vs main vs the own arithmetic and the Judge.

    Args:
        task: (version, style, corpus).
    """
    try:
        version, style, corpus = task
        probe = os.path.join(probes_dir(), test_abort_engines.PROBE_PREFIX + version)
        div, main = div_paths(style), main_paths(style)
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        div_judge = test_abort_engines.Judge(div["ttf"], div["display_map"], boundary)
        main_judge = test_abort_engines.Judge(main["ttf"], main["display_map"], boundary)
        uhb = Font(div)
        summary = {"version": version, "style": style, "groups": {}}
        for group, lines in corpus.items():
            counts = dict.fromkeys(OUTCOMES, 0)
            stats = {"cases": len(lines), "engine_failures": 0, "differs_from_uharfbuzz": 0,
                     "own_arith_mismatch": 0, "decoders_disagree": 0, "examples": []}
            for start in range(0, len(lines), 1000):
                batch = lines[start:start + 1000]
                shaped = probe_cases(probe, div["ttf"], [(text, None, None) for text in batch])
                for text, (ok, names, clusters) in zip(batch, shaped):
                    outcome, seen, agree = div_judge.judge(names, clusters, text)
                    counts[outcome] += 1
                    stats["engine_failures"] += int(not ok)
                    stats["decoders_disagree"] += int(not agree)
                    reference = uhb.seen(text)[0]
                    differs = seen != reference
                    stats["differs_from_uharfbuzz"] += int(differs)
                    arith_bad = group in ("edges", "random", "multi") and seen != expected_line(text.lstrip(SPACE), False, 4) \
                        and seen != SPACE + expected_line(text.lstrip(SPACE), False, 4)
                    stats["own_arith_mismatch"] += int(arith_bad)
                    if (outcome != OUTCOME_CORRECT and outcome != test_abort_safety.OUTCOME_NO_RESULT
                            or differs or arith_bad or not agree) and len(stats["examples"]) < 12:
                        stats["examples"].append({"input": text[:160], "seen": seen[-160:], "uharfbuzz": reference[-160:],
                                                  "outcome": outcome, "ok": ok})
            stats["outcomes"] = counts
            summary["groups"][group] = stats
        return summary
    except Exception as error:
        raise RuntimeError(f"engines_task({task[0]}, {task[1]}) failed: {error}") from error


def check_engines(arguments):
    """Six real HarfBuzz versions at default budgets (K = 4, both styles).

    Args:
        arguments: parsed arguments (count, seed, jobs).
    """
    try:
        tasks = []
        for style in STYLES:
            corpus = engine_corpus(style, arguments.count, arguments.seed)
            for version in ALL_VERSIONS:
                tasks.append((version, style, corpus))
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            summaries = list(pool.map(engines_task, tasks))
        for summary in summaries:
            for group, entry in summary["groups"].items():
                print(f"[{summary['version']:>6} {summary['style']:7s} {group:8s}] {entry['cases']:5d}: "
                      + " ".join(f"{key} {value}" for key, value in entry["outcomes"].items())
                      + f" | engine-fail {entry['engine_failures']} != uharfbuzz {entry['differs_from_uharfbuzz']}"
                      + f" own-arith {entry['own_arith_mismatch']} decoders {entry['decoders_disagree']}")
                for example in entry["examples"][:3]:
                    print("    ", example)
        print("report ->", write_json("engines.json", summaries))
        return summaries
    except Exception as error:
        raise RuntimeError(f"check_engines failed: {error}") from error


# --------------------------------------------------------------------------------------------- abort sweep


def sweep_bodies():
    """Return the bodies of the division abort corpus (each '=' piece gets the style prefix)."""
    try:
        return [
            "1/10=", "10001/1000=", "100000/9999=", "1000/999=", "1000/37=", "84/12=", "5/00=", "5/0000=", "0/37=",
            "9/1234=", "100/007=", "10000/1001=", "99999999999999999999/9999=", "12345678901234567890/77=",
            "10000000000000000000/1000=", "17/5= 1000/37= 22/7=", "1+1= 10001/1000= 12×9=", "1/10= 1/10= 1/10=",
            "1000/37=27r1 1/10=", "84/12= -3+5= 100100/1000=",
        ]
    except Exception as error:
        raise RuntimeError(f"sweep_bodies failed: {error}") from error


def sweep_lines_for(style):
    """Return the sweep lines of one style (Strict: every expression gets a leading space).

    Args:
        style: REGULAR or STRICT.
    """
    try:
        prefix = style_prefix(style)
        lines = []
        for body in sweep_bodies():
            parts = body.split(SPACE)
            line = SPACE.join(prefix + part if part.endswith(EQUAL) and index == 0 else part
                              for index, part in enumerate(parts))
            if style == REGULAR and body.startswith("84/12= -3+5="):
                line = "84/12= -3+5= 100100/1000="
            lines.append(line)
        return lines
    except Exception as error:
        raise RuntimeError(f"sweep_lines_for({style}) failed: {error}") from error


def dense_plan(costs, lookup_names, samples, full):
    """Budgets: every op inside the six grid lookups, SEAL and REVEAL; `samples` evenly spaced elsewhere.

    Args:
        costs: [c_0 .. c_n] (ops after k lookups).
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
    """Worker: sweep the division corpus of one (version, style, features) with test_abort_engines.sweep_font.

    Args:
        task: dict for test_abort_engines.sweep_font plus "lines" and "work".
    """
    try:
        lines = task["lines"]
        test_abort_engines.WORK_DIR = task["work"]
        test_abort_engines.corpus = lambda _max_digits, _boundary, _tier1=None: list(lines)
        test_abort_engines.plan_budgets = dense_plan
        summary = test_abort_engines.sweep_font(task)
        summary["kdiv_hits"] = {name: summary["lookup_hits"].get(name, 0) for name in DENSE_LOOKUPS}
        return summary
    except Exception as error:
        raise RuntimeError(f"sweep_task({task.get('version')}, {task.get('label')}) failed: {error}") from error


def check_sweep(arguments):
    """Per-op abort sweep on the real engines: every op in the grid lookups, SEAL and REVEAL.

    Args:
        arguments: parsed arguments (versions, styles, samples, full, jobs).
    """
    try:
        os.environ[test_abort_engines.PROBE_DIR_ENV] = probes_dir()
        work = ensure_dir(os.path.join(SCRATCH, "abort"))
        test_abort_engines.WORK_DIR = work
        tasks = []
        for style in arguments.styles.split(","):
            paths = div_paths(style)
            label = f"{WORK_LABEL}-{style}"
            prefix_fonts = test_abort_engines.truncated_fonts(paths["ttf"], label, False, paths["display_map"])
            lines = sweep_lines_for(style)
            for version in arguments.versions.split(","):
                probe = test_abort_engines.find_probe(version)
                if probe is None:
                    raise RuntimeError(f"no probe for {version}")
                for features in ("", SS02):
                    tasks.append({"version": version, "probe": probe, "label": label, "font": paths["ttf"],
                                  "display": paths["display_map"], "boundary": test_harfbuzz.STYLE_BOUNDARY[style],
                                  "samples": arguments.samples, "full": arguments.full, "prefix_fonts": prefix_fonts,
                                  "control": False, "features": features, "lines": lines, "work": work})
        started = time.time()
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            summaries = list(pool.map(sweep_task, tasks))
        for summary in summaries:
            totals = summary["totals"]
            print(f"[{summary['version']:>6} {summary['font']:>20}] {sum(totals.values()):7d} cuts: "
                  + " ".join(f"{key} {value}" for key, value in totals.items())
                  + "  hits " + " ".join(f"{key} {value}" for key, value in summary["kdiv_hits"].items()))
            for problem in summary["problems"][:10]:
                print("    PROBLEM", problem)
            for line in summary["lines"]:
                for example in line["examples"]:
                    if example["outcome"] == OUTCOME_WRONG:
                        print("    WRONG", line["text"][:60], example)
        print(f"elapsed {time.time() - started:.0f} s")
        name = arguments.report or f"sweep-{arguments.versions.replace(',', '_')}.json"
        print("report ->", write_json(name, summaries))
        return summaries
    except Exception as error:
        raise RuntimeError(f"check_sweep failed: {error}") from error


FORM_LOOKUPS = ("ZEROS", constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL)


def check_forms(arguments):
    """Census of every distinct display a cut in ZEROS, SEAL or REVEAL leaves (every budget in them), per line,
    on 14.2.1 and 15.2.0, plain and ss02, both styles; for reading by hand (does a pending form read as a
    different number?).

    Args:
        arguments: parsed arguments (styles).
    """
    try:
        os.environ[test_abort_engines.PROBE_DIR_ENV] = probes_dir()
        work = ensure_dir(os.path.join(SCRATCH, "abort"))
        test_abort_engines.WORK_DIR = work
        report = {}
        for style in arguments.styles.split(","):
            paths = div_paths(style)
            fonts = test_abort_engines.truncated_fonts(paths["ttf"], f"{WORK_LABEL}-{style}", False, paths["display_map"])
            names = test_abort_engines.rlig_lookup_names(False, paths["display_map"])
            lines = sweep_lines_for(style)
            for version in ("14.2.1", "15.2.0"):
                probe = test_abort_engines.find_probe(version)
                for features in ("", SS02):
                    judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"],
                                                     test_harfbuzz.STYLE_BOUNDARY[style], remainder_form=bool(features))
                    per = [test_abort_engines.run_probe(probe, path, [(text, test_abort_engines.UNLIMITED)
                                                                      for text in lines], features) for path in fonts]
                    key = f"{version} {style} {features or 'plain'}"
                    entry = report.setdefault(key, {})
                    for index, text in enumerate(lines):
                        costs = [per[count][index][1] for count in range(len(fonts))]
                        budgets = []
                        for position, name in enumerate(names):
                            if name in FORM_LOOKUPS:
                                budgets += list(range(costs[position], costs[position + 1] + 1))
                        shaped = test_abort_engines.run_probe(probe, paths["ttf"],
                                                              [(text, budget) for budget in budgets], features)
                        forms = {}
                        for (_ok, _used, glyph_names, clusters) in shaped:
                            outcome, seen, agree = judge.judge(glyph_names, clusters, text)
                            label = f"{outcome}{'' if agree else ' DECODERS-DISAGREE'}: {seen}"
                            forms[label] = forms.get(label, 0) + 1
                        entry[text] = forms
                        print(f"[forms {key}] {text!r}: {len(budgets)} cuts, {len(forms)} distinct")
                        for label, count in sorted(forms.items()):
                            print(f"      {count:4d}  {label}")
        print("report ->", write_json(f"forms-K{DEFAULT_K}.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_forms failed: {error}") from error


def pending_forms_report(arguments):
    """List every distinct pending form seen in a sweep report (does any read as a different number?).

    Args:
        arguments: parsed arguments (report).
    """
    try:
        with open(os.path.join(RESULTS, arguments.report), encoding="utf-8") as handle:
            summaries = json.load(handle)
        forms = {}
        for summary in summaries:
            for line in summary["lines"]:
                for example in line["examples"]:
                    forms.setdefault(line["text"], set()).add(example["seen"])
        for text, seen_set in forms.items():
            print(text, "->", sorted(seen_set))
        return forms
    except Exception as error:
        raise RuntimeError(f"pending_forms_report failed: {error}") from error


# --------------------------------------------------------------------------------------------- output cap and packing


def lencap_lines(style):
    """Return (max_len sweep lines, packed lines at default budgets) of one style.

    Args:
        style: REGULAR or STRICT.
    """
    try:
        prefix = style_prefix(style)
        widest = prefix + "12345678901234567890/" + "4" * min(DEFAULT_K, 2) + "="
        widest_k = prefix + "12345678901234567890/" + "7" * DEFAULT_K + "="
        sweep = [prefix + "1/10=", prefix + "1000/37=", widest, prefix + "10001/1000= 22/7= 1+1="]
        packed = []
        for count in (10, 50, 100, 200, 400, 800):
            packed.append(SPACE.join([prefix + "1000/37="] * count))
            packed.append(SPACE.join([widest] * count))
            packed.append(SPACE.join([prefix + "1/10="] * count))
            packed.append(SPACE.join([prefix + "1/10=", prefix + "1+1=", prefix + "17/5="] * max(1, count // 3)))
            packed.append(SPACE.join([prefix + "99999999999999999999/9999="] * count))
            packed.append(SPACE.join([widest_k] * count))
            packed.append(SPACE.join([widest, prefix + "1+1="] * (count // 2)))
        return sweep, packed
    except Exception as error:
        raise RuntimeError(f"lencap_lines failed: {error}") from error


DEEP_RECURSION_LIMIT = 200000
DEEP_STACK_BYTES = 512 * 1024 * 1024


def run_deep(function, *arguments):
    """Run a function in a thread with a large stack and recursion limit (testlib.Oracle recurses once per
    expression of a packed line) and return its result.

    Args:
        function: callable.
        arguments: its arguments.
    """
    try:
        import threading

        outcome = {}

        def target():
            """Thread body: store the result or the error."""
            try:
                outcome["value"] = function(*arguments)
            except Exception as error:
                outcome["error"] = error

        sys.setrecursionlimit(DEEP_RECURSION_LIMIT)
        threading.stack_size(DEEP_STACK_BYTES)
        worker = threading.Thread(target=target)
        worker.start()
        worker.join()
        if "error" in outcome:
            raise outcome["error"]
        return outcome["value"]
    except Exception as error:
        raise RuntimeError(f"run_deep failed: {error}") from error


def lencap_task(task):
    """Worker: run lencap_work with a deep stack.

    Args:
        task: (version, style).
    """
    try:
        return run_deep(lencap_work, task)
    except Exception as error:
        raise RuntimeError(f"lencap_task({task}) failed: {error}") from error


def lencap_work(task):
    """Worker: one version and style: max_len sweep and packed lines.

    Args:
        task: (version, style).
    """
    try:
        version, style = task
        probe = os.path.join(probes_dir(), test_abort_engines.PROBE_PREFIX + version)
        paths = div_paths(style)
        main = main_paths(style)
        judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"], test_harfbuzz.STYLE_BOUNDARY[style])
        main_judge = test_abort_engines.Judge(main["ttf"], main["display_map"], test_harfbuzz.STYLE_BOUNDARY[style])
        sweep, packed = lencap_lines(style)
        counts, examples = dict.fromkeys(OUTCOMES, 0), []
        for text in sweep:
            needed = len(probe_cases(probe, paths["ttf"], [(text, None, None)])[0][1])
            caps = sorted(set(range(len(text), needed + 2, max(1, (needed - len(text)) // 400))) | {needed - 1, needed})
            shaped = probe_cases(probe, paths["ttf"], [(text, None, cap) for cap in caps], fresh=True)
            for cap, (_ok, names, clusters) in zip(caps, shaped):
                outcome, seen, _agree = judge.judge(names, clusters, text)
                counts[outcome] += 1
                if outcome in (OUTCOME_WRONG, OUTCOME_PENDING) and len(examples) < 8:
                    examples.append({"cap": cap, "outcome": outcome, "seen": seen[-120:]})
        packed_counts, packed_examples = dict.fromkeys(OUTCOMES, 0), []
        main_packed = dict.fromkeys(OUTCOMES, 0)
        for text in packed:
            (ok, names, clusters), = probe_cases(probe, paths["ttf"], [(text, None, None)])
            outcome, seen, _agree = judge.judge(names, clusters, text)
            packed_counts[outcome] += 1
            (_main_ok, main_names, main_clusters), = probe_cases(probe, main["ttf"], [(text, None, None)])
            main_outcome, _main_seen, _main_agree = main_judge.judge(main_names, main_clusters, text)
            main_packed[main_outcome] += 1
            if outcome != OUTCOME_CORRECT and len(packed_examples) < 12:
                packed_examples.append({"length": len(text), "unit": text[:30], "ok": ok, "outcome": outcome,
                                        "glyphs": len(names), "growth": round(len(names) / len(text), 2),
                                        "seen_tail": seen[-80:]})
        return {"version": version, "style": style, "maxlen": counts, "maxlen_examples": examples,
                "packed": packed_counts, "packed_main": main_packed, "packed_examples": packed_examples}
    except Exception as error:
        raise RuntimeError(f"lencap_task({task}) failed: {error}") from error


def check_expandcaps(arguments):
    """Where do the lencap max_len caps fall? Buffer length after each rlig lookup (truncated fonts of the sweep's
    work directory) for the lencap sweep lines, and how many swept caps lie inside each growing lookup (PAD,
    KDIV_EXPAND), i.e. could stop the shaping there. Needs the truncated fonts written by `sweep`.

    Args:
        arguments: parsed arguments (styles).
    """
    try:
        report = {}
        for style in arguments.styles.split(","):
            paths = div_paths(style)
            names = test_abort_engines.rlig_lookup_names(False, paths["display_map"])
            work = os.path.join(SCRATCH, "abort", f"{WORK_LABEL}-{style}")
            shapers = [testlib.HarfBuzzShaper(os.path.join(work, f"first-{count:02d}.ttf"))
                       for count in range(len(names) + 1)]
            sweep, _packed = lencap_lines(style)
            rows = []
            for text in sweep:
                lengths = [len(shaper.shape(text)[0]) for shaper in shapers]
                needed = lengths[-1]
                caps = sorted(set(range(len(text), needed + 2, max(1, (needed - len(text)) // 400))) | {needed - 1, needed})
                inside = {}
                for index, name in enumerate(names):
                    low, high = lengths[index], lengths[index + 1]
                    if high > low:
                        inside[name] = {"before": low, "after": high,
                                        "caps_inside": sum(1 for cap in caps if low <= cap < high)}
                rows.append({"input": text, "final": needed, "caps": len(caps), "growing_lookups": inside})
                print(f"[expandcaps {style}] {text[:40]!r}: final {needed}, {len(caps)} caps; "
                      + "; ".join(f"{name} {entry['before']}->{entry['after']} ({entry['caps_inside']} caps)"
                                  for name, entry in inside.items()))
            report[style] = rows
        print("report ->", write_json("expandcaps.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_expandcaps failed: {error}") from error


def check_lencap(arguments):
    """max_len sweep and packed lines on the six engines.

    Args:
        arguments: parsed arguments (jobs).
    """
    try:
        tasks = [(version, style) for style in STYLES for version in ALL_VERSIONS]
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            reports = list(pool.map(lencap_task, tasks))
        for entry in reports:
            print(f"[{entry['version']:>6} {entry['style']:7s}] max_len " + " ".join(f"{key} {value}" for key, value in entry["maxlen"].items())
                  + " | packed " + " ".join(f"{key} {value}" for key, value in entry["packed"].items())
                  + " | main packed (unit lines without a grid) " + " ".join(f"{key} {value}" for key, value in entry["packed_main"].items()))
            for example in entry["maxlen_examples"] + entry["packed_examples"]:
                print("    ", example)
        print("report ->", write_json(f"lencap-K{DEFAULT_K}.json", reports))
        return reports
    except Exception as error:
        raise RuntimeError(f"check_lencap failed: {error}") from error


# --------------------------------------------------------------------------------------------- CoreText


def check_coretext(arguments):
    """CoreText (ctbatch, macOS): packed division lines and a sample of edges; growth per line.

    Args:
        arguments: parsed arguments.
    """
    try:
        sys.path.insert(0, TESTS)
        import test_coretext  # noqa: E402

        report = {}
        for style in STYLES:
            paths = div_paths(style)
            prefix = style_prefix(style)
            lines = [prefix + piece for piece in edge_pieces(4)[::3]]
            for count in (1, 10, 50, 100, 200, 300, 400):
                for unit in ("1000/37=", "12345678901234567890/77=", "1/10=", "99999999999999999999/9999="):
                    lines.append(SPACE.join([prefix + unit] * count))
            report[style] = run_ctbatch(test_coretext, paths, lines, style)
        print("report ->", write_json("coretext.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_coretext failed: {error}") from error


def run_ctbatch(test_coretext, paths, lines, style):
    """Shape lines with CoreText and judge them; return counts and examples.

    Args:
        test_coretext: the imported module.
        paths: font paths.
        lines: input lines.
        style: style name.
    """
    try:
        judge = test_abort_engines.Judge(paths["ttf"], paths["display_map"], test_harfbuzz.STYLE_BOUNDARY[style])
        shaped = test_coretext.shape_with_coretext(paths["ttf"], lines) if hasattr(test_coretext, "shape_with_coretext") \
            else ctbatch_shape(paths["ttf"], lines)
        counts, examples, worst = dict.fromkeys(OUTCOMES, 0), [], 0.0
        for text, (names, clusters) in zip(lines, shaped):
            outcome, seen, _agree = judge.judge(names, clusters, text)
            counts[outcome] += 1
            growth = len(names) / max(1, len(text))
            worst = max(worst, growth)
            if outcome != OUTCOME_CORRECT and len(examples) < 12:
                examples.append({"length": len(text), "unit": text[:30], "outcome": outcome, "glyphs": len(names),
                                 "growth": round(growth, 2), "seen_tail": seen[-60:]})
        print(f"[coretext {style}] {len(lines)} lines: " + " ".join(f"{key} {value}" for key, value in counts.items())
              + f"; worst growth {worst:.2f}x")
        for example in examples:
            print("    ", example)
        return {"lines": len(lines), "outcomes": counts, "worst_growth": worst, "examples": examples}
    except Exception as error:
        raise RuntimeError(f"run_ctbatch failed: {error}") from error


def ctbatch_shape(font_path, lines):
    """Shape lines with glyphcalc/build/ctbatch; return [(names, clusters)].

    Args:
        font_path: TTF path.
        lines: input lines.
    """
    try:
        binary = os.path.join(REPO, "glyphcalc", "build", "ctbatch")
        work = ensure_dir(os.path.join(SCRATCH, "ct"))
        path = os.path.join(work, f"ct-{os.getpid()}.txt")
        with open(path, "w", encoding="utf-8") as handle:
            for text in lines:
                handle.write(" ".join(f"{ord(character):x}" for character in text) + "\n")
        completed = subprocess.run([binary, font_path, path], capture_output=True, text=True, check=True)
        return parse_ctbatch(completed.stdout, font_path, len(lines))
    except Exception as error:
        raise RuntimeError(f"ctbatch_shape failed: {error}") from error


def parse_ctbatch(output, font_path, expected_count):
    """Parse ctbatch output (one line per input: glyph id=cluster items) into (names, clusters).

    Args:
        output: stdout.
        font_path: TTF (for glyph names).
        expected_count: number of input lines.
    """
    try:
        shaper = testlib.HarfBuzzShaper(font_path)
        results = []
        for line in output.splitlines():
            names, clusters = [], []
            for item in line.split():
                glyph_id, cluster = item.split("=")
                names.append(shaper.glyph_names[int(glyph_id)])
                clusters.append(int(cluster))
            results.append((names, clusters))
        if len(results) != expected_count:
            raise RuntimeError(f"ctbatch returned {len(results)} lines for {expected_count}")
        return results
    except Exception as error:
        raise RuntimeError(f"parse_ctbatch failed: {error}") from error


# --------------------------------------------------------------------------------------------- glyphs


def check_glyphs(arguments):
    """The hNull family and the other new result glyphs: advance, outline, post name; LCD build.

    Args:
        arguments: parsed arguments.
    """
    try:
        from fontTools.ttLib import TTFont

        report = {}
        for div_digits in K_VALUES:
            for style in STYLES:
                paths = div_paths(style, div_digits)
                font = TTFont(paths["ttf"])
                order = font.getGlyphOrder()
                hmtx, glyf = font["hmtx"], font["glyf"]
                rows = {}
                for glyph_name in order:
                    internal = constants.internal_glyph_name(glyph_name)
                    if internal in ("hNull", "hsNull", "resNull", "hRem", "hsRem", "resRem", "bq", "hErr", "resErr"):
                        glyph = glyf[glyph_name]
                        rows[internal] = {"post": glyph_name, "advance": hmtx[glyph_name][0],
                                          "contours": glyph.numberOfContours if hasattr(glyph, "numberOfContours") else None,
                                          "components": [component.glyphName for component in glyph.components]
                                          if glyph.isComposite() else []}
                report[f"K{div_digits} {style}"] = rows
                print(f"[glyphs K{div_digits} {style}]", json.dumps(rows, ensure_ascii=False))
        print("report ->", write_json("glyphs.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_glyphs failed: {error}") from error


def check_lcd(arguments):
    """LCD (COLRv0) with the prototype: reproduce the build failure, then build a harness copy in which the
    empty result glyph gets no COLR layers (a test-side patch of glyph_inventory.has_color_layers, nothing in
    glyphcalc/src changes) and shape a few grid lines with it.

    Args:
        arguments: parsed arguments.
    """
    try:
        sys.path.insert(0, os.path.join(REPO, "glyphcalc", "src"))
        import build_font  # noqa: E402
        import glyph_inventory  # noqa: E402

        out_dir = ensure_dir(os.path.join(SCRATCH, "lcd"))
        report = {}
        try:
            build_font.build_font(output_dir=out_dir, use_colr=True, boundary_mode=constants.BOUNDARY_LOOSE,
                                  div_digits=4)
            report["unpatched_build"] = "built"
        except Exception as error:
            report["unpatched_build"] = f"FAILED: {str(error)[:200]}"
        print("[lcd] unpatched build:", report["unpatched_build"])
        original = glyph_inventory.has_color_layers

        def patched(spec):
            """Like has_color_layers, but no layers for a result glyph whose component is empty (resNull).

            Args:
                spec: GlyphSpec.
            """
            try:
                return original(spec) and bool(spec.component)
            except Exception as error:
                raise RuntimeError(f"patched has_color_layers failed: {error}") from error

        glyph_inventory.has_color_layers = patched
        build_font.inventory.has_color_layers = patched
        stats = build_font.build_font(output_dir=out_dir, use_colr=True, boundary_mode=constants.BOUNDARY_LOOSE,
                                      div_digits=4)
        report["patched_build"] = {key: stats[key] for key in ("glyph_count", "colr_result_glyphs")}
        from fontTools.ttLib import TTFont

        ttf = os.path.join(out_dir, "GlyphCalcDiv-LCD.ttf")
        colr = TTFont(ttf)["COLR"].ColorLayers
        report["resNull_has_layers"] = any(constants.internal_glyph_name(name) == "resNull" for name in colr)
        font = Font({"ttf": ttf, "display_map": os.path.join(out_dir, "GlyphCalcDiv-LCD.display.json")})
        rows = []
        for text in ("1000/37=", "10001/1000=", "1000/999=", "84/12=", "5/00=", "17/5= 1000/37= 22/7="):
            rows.append({"input": text, "seen": font.seen(text)[0], "expected": expected_line(text, False, 4)})
        report["lines"] = rows
        for row in rows:
            print("[lcd patched]", row)
        print("[lcd] resNull has COLR layers in the patched build:", report["resNull_has_layers"])
        print("report ->", write_json("lcd.json", report))
        return report
    except Exception as error:
        raise RuntimeError(f"check_lcd failed: {error}") from error


# --------------------------------------------------------------------------------------------- main


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("checks", nargs="+")
        parser.add_argument("--count", type=int, default=3000)
        parser.add_argument("--seed", type=int, default=6062)
        parser.add_argument("--jobs", type=int, default=3)
        parser.add_argument("--versions", default=SWEEP_VERSIONS)
        parser.add_argument("--styles", default=",".join(STYLES))
        parser.add_argument("--samples", type=int, default=24)
        parser.add_argument("--full", action="store_true")
        parser.add_argument("--report", default="")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run the requested checks.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        checks = {"arith": check_arith, "context": check_context, "marks": check_marks, "misread": check_misread,
                  "engines": check_engines, "sweep": check_sweep, "lencap": check_lencap, "coretext": check_coretext,
                  "glyphs": check_glyphs, "pending": pending_forms_report, "lcd": check_lcd, "forms": check_forms, "expandcaps": check_expandcaps}
        for name in arguments.checks:
            started = time.time()
            checks[name](arguments)
            print(f"== {name} done in {time.time() - started:.0f} s")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
