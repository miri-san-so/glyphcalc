#!/usr/bin/env python3
"""Shape the same lines on two fonts with the same glyph order and count any difference in glyph IDs, clusters
or advances (research/grid-b.md §4.2: B0 against v3.1).

Usage:
    python3 research/artifacts/grid-b/identity_check.py REFERENCE.ttf CANDIDATE.ttf [--lines 20000] [--seed 7]
"""

import argparse
import random
import sys

OPERATORS = ("/", "/", "/", "÷", "+", "-", "*", "×")
FEATURE_SETS = ({}, {"ss02": True}, {"ss01": True})
MAX_SHOWN = 5


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("reference")
        parser.add_argument("candidate")
        parser.add_argument("--lines", type=int, default=20000)
        parser.add_argument("--seed", type=int, default=7)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def random_line(random_source):
    """Return a random line: one to three expressions, mostly divisions, sometimes with text around them.

    Args:
        random_source: random.Random.
    """
    try:
        parts = []
        for _expression in range(random_source.choice((1, 1, 1, 2, 3))):
            left = str(random_source.randint(0, 10 ** random_source.randint(1, 20) - 1))
            right = str(random_source.randint(0, 10 ** random_source.randint(1, 4) - 1))
            parts.append(f"{left}{random_source.choice(OPERATORS)}{right}=")
        separator = random_source.choice((" ", " and ", ", "))
        return random_source.choice(("", "x ", "is ")) + separator.join(parts) + random_source.choice(("", " ok", "."))
    except Exception as error:
        raise RuntimeError(f"random_line failed: {error}") from error


def shape_signature(harfbuzz, font, text, features):
    """Return [(glyph id, cluster, advance)] for one line.

    Args:
        harfbuzz: the uharfbuzz module.
        font: uharfbuzz Font.
        text: the line.
        features: feature dict.
    """
    try:
        buffer = harfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        harfbuzz.shape(font, buffer, features)
        return [(info.codepoint, info.cluster, position.x_advance)
                           for info, position in zip(buffer.glyph_infos, buffer.glyph_positions)]
    except Exception as error:
        raise RuntimeError(f"shape_signature failed: {error}") from error


def main(argv=None):
    """Compare the two fonts; exit status 1 on any difference.

    Args:
        argv: argument list.
    """
    try:
        import uharfbuzz

        arguments = parse_arguments(argv)
        fonts = []
        for path in (arguments.reference, arguments.candidate):
            with open(path, "rb") as font_file:
                fonts.append(uharfbuzz.Font(uharfbuzz.Face(font_file.read())))
        random_source = random.Random(arguments.seed)
        differences = []
        shaped = 0
        for _index in range(arguments.lines):
            text = random_line(random_source)
            for features in FEATURE_SETS:
                reference = shape_signature(uharfbuzz, fonts[0], text, features)
                candidate = shape_signature(uharfbuzz, fonts[1], text, features)
                shaped += 1
                if reference != candidate:
                    differences.append((text, features))
        print(f"identity: {shaped} shapings (default, ss02, ss01), {len(differences)} differences")
        for text, features in differences[:MAX_SHOWN]:
            print(f"  {text!r} {features}")
        return 1 if differences else 0
    except Exception as error:
        print(f"identity_check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
