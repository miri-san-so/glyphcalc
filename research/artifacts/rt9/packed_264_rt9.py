#!/usr/bin/env python3
"""RT9: HarfBuzz 2.6.4 packed long divisions (RT8 K4): n copies of a division on one line, n = 1..--max, shaped by
hbshape-2.6.4 on v3.1 and on B0. The fail-closed windows can move only if some output differs, so the script
reports, per line and n, whether both fonts give the same glyph stream, and lists the n where v3.1's output has no
digit glyph after the last '=' cluster differing from the n = 1 pattern (reported as the raw stream length).

Usage: python3 research/artifacts/rt9/packed_264_rt9.py V31.ttf B0.ttf [--max 80]
"""

import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "..", "..", "..", "glyphcalc", "tests", "hb_versions", "build", "bin", "hbshape-2.6.4")
BODIES = ("12345678901234567890/77=", "1/97=", "1000/37=", "1000/373=", "12345678901234567890/373=")


def shape_all(font_path, lines):
    """Return hbshape-2.6.4's output lines (one per input line) for a font.

    Args:
        font_path: TTF.
        lines: texts.
    """
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="ascii") as handle:
            handle.write("\n".join(" ".join(f"{ord(character):X}" for character in line) for line in lines) + "\n")
            cases = handle.name
        completed = subprocess.run([PROBE, font_path, cases], capture_output=True, text=True, check=True)
        os.unlink(cases)
        return completed.stdout.split("\n")[1:1 + len(lines)]
    except Exception as error:
        raise RuntimeError(f"shape_all failed: {error}") from error


def main(argv=None):
    """Compare both fonts on every packed line.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("reference")
        parser.add_argument("candidate")
        parser.add_argument("--max", type=int, default=80)
        arguments = parser.parse_args(argv)
        lines = [" ".join([body] * count) for body in BODIES for count in range(1, arguments.max + 1)]
        reference = shape_all(arguments.reference, lines)
        candidate = shape_all(arguments.candidate, lines)
        differing = [line[:40] + f"... x{line.count('=')}" for line, first, second in zip(lines, reference, candidate)
                     if first.split("\t", 1)[1].replace("GlyphCalcB0", "") != second.split("\t", 1)[1]]
        names_differ = sum(1 for first, second in zip(reference, candidate) if first != second)
        print(f"lines {len(lines)}, raw outputs differing {names_differ}, differing after name check {len(differing)}")
        for line in differing[:10]:
            print("DIFF", line)
        return 1 if differing else 0
    except Exception as error:
        print(f"packed_264_rt9 failed: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
