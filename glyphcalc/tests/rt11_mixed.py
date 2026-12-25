#!/usr/bin/env python3
"""RT11 attack 3 and growth: mixed expressions and chains compared with v3.3 and the Oracle, plus glyph growth.

Usage: rt11_mixed.py [COUNT]. Labels: MEASURED = run on this machine.
"""

import os
import tempfile
import random
import sys

CHECK_DIR = os.environ.get("RT11_CHECK_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                                  "research", "artifacts", "v3.4", "check"))
SCRATCH = os.environ.get("GLYPHCALC_SCRATCH", os.path.join(tempfile.gettempdir(), "glyphcalc-rt11"))
sys.path.insert(0, CHECK_DIR)

import check_lib  # noqa: E402

CAND_DIR = os.path.join(SCRATCH, "stage", "candidate")
BASE_DIR = os.path.join(SCRATCH, "stage", "baseline")
OPS = ["*", "\u00d7", "+", "\u2212", "-", "/", "\u00f7", "x"]
FILLERS = ["", " ", "\u00a0", "a", "\n", ",", " and "]


def rand_number(source):
    """Return a random operand text, sometimes with a decimal point or leading zeros.

    Args:
        source: random.Random.
    """
    try:
        length = source.choice([1, 1, 2, 3, 5, 8, 12, 20, 21])
        digits = "".join(source.choice(source.choice(["0123456789", "9", "09"])) for _ in range(length))
        if source.random() < 0.1:
            digits = digits + "." + source.choice(["5", "25", "0", "999"])
        return digits
    except Exception as error:
        raise RuntimeError(f"rand_number failed: {error}") from error


def rand_line(source, prefix):
    """Return a random line of 1..5 chained or separate expressions mixing operators.

    Args:
        source: random.Random.
        prefix: sentinel prefix of the style.
    """
    try:
        parts = []
        for _expr in range(source.randint(1, 4)):
            chain = rand_number(source)
            for _term in range(source.choice([1, 1, 1, 2, 3])):
                chain += source.choice(OPS[:2] * 3 + OPS) + rand_number(source)
            parts.append(prefix + chain + source.choice(["=", "=", "=", "=?", ""]))
        line = parts[0]
        for part in parts[1:]:
            line += source.choice(FILLERS) + part
        return line
    except Exception as error:
        raise RuntimeError(f"rand_line failed: {error}") from error


def main():
    """Run the attack for both styles, plain and ss02."""
    try:
        count = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
        total_diff = total_lines = 0
        worst_growth = {}
        for style in ("Regular", "Strict"):
            context = check_lib.get_context(style, check_lib.fontset_in(CAND_DIR)[style],
                                            check_lib.fontset_in(BASE_DIR)[style])
            for feature in ("plain", "ss02"):
                source = random.Random(1103 + len(feature))
                lines = [rand_line(source, context.prefix) for _ in range(count)]
                summary = check_lib.new_summary({"style": style})
                check_lib.compare_lines(context, lines, feature, "mixed", True, summary)
                total_diff += summary["differences"]
                total_lines += summary["lines"]
                print(style, feature, summary["lines"], "diff", summary["differences"], "oracle", summary["oracle"],
                      flush=True)
                for example in summary["difference_examples"][:5] + summary["oracle_examples"][:5]:
                    print("   ", example, flush=True)
        features = check_lib.FEATURE_SETS["plain"]
        for style in ("Regular", "Strict"):
            context = check_lib.get_context(style, check_lib.fontset_in(CAND_DIR)[style],
                                            check_lib.fontset_in(BASE_DIR)[style])
            best = (0, "")
            for left in range(1, 21):
                for right in range(1, 21):
                    for digit in "19":
                        text = f"{context.prefix}{digit * left}\u00d7{digit * right}="
                        _sig, ids, _clu = context.candidate.shape(text, features)
                        ratio = len(ids) / len(text)
                        if ratio > best[0]:
                            best = (ratio, text)
                        _s2, bids, _c2 = context.baseline.shape(text, features)
                        if len(ids) != len(bids):
                            print("growth length differs from v3.3", text, len(ids), len(bids))
            worst_growth[style] = best
        print("growth (output glyphs / input characters, shaped output only)", worst_growth)
        print("TOTAL", total_lines, "diff", total_diff)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
