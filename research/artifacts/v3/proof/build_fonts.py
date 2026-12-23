#!/usr/bin/env python3
"""Build small-frame GlyphCalc fonts for the proof: the unchanged generator with W integer digits.

Usage:
    python3 research/artifacts/v3/proof/build_fonts.py --frames 3,4,5,8

Each font is glyphcalc/src/build_font.build_font(max_digits=N (20), addsub_digits=W) written into
research/artifacts/v3/proof/build/W<W>/ (git-ignored). Only W changes: F = 8 fraction digits,
M = 4 chain operands, x and / with N = 20 are all as shipped. ``addsub_digits`` is an existing
parameter of the generator (the shipped fonts use W = 160), so glyphcalc/src is not modified.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import build_font  # noqa: E402  (glyphcalc/src/build_font.py)


def font_paths(frame):
    """Return (ttf path, display map path) of the small-frame font with W = frame.

    Args:
        frame: W.
    """
    try:
        directory = pc.SMALL_FONT_DIR_TEMPLATE.format(width=frame)
        basename = pc.constants.font_basename(pc.SMALL_FONT_STYLE)
        return os.path.join(directory, basename + ".ttf"), os.path.join(directory, basename + ".display.json")
    except Exception as error:
        raise RuntimeError(f"font_paths({frame}) failed: {error}") from error


def ensure_font(frame, rebuild=False):
    """Build the W = frame font unless it exists; return (ttf path, display map path).

    Args:
        frame: W.
        rebuild: build even when the files exist.
    """
    try:
        ttf_path, display_path = font_paths(frame)
        if rebuild or not (os.path.exists(ttf_path) and os.path.exists(display_path)):
            os.environ.setdefault(pc.SOURCE_DATE_EPOCH_VARIABLE, pc.SOURCE_DATE_EPOCH)
            build_font.build_font(max_digits=pc.constants.DEFAULT_MAX_DIGITS, output_dir=os.path.dirname(ttf_path),
                                  addsub_digits=frame)
        return ttf_path, display_path
    except Exception as error:
        raise RuntimeError(f"ensure_font({frame}) failed: {error}") from error


def main(argv=None):
    """Build the requested frames.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frames", default="3", help="comma-separated W values")
        parser.add_argument("--rebuild", action="store_true")
        arguments = parser.parse_args(argv)
        for frame in (int(value) for value in arguments.frames.split(",")):
            print(ensure_font(frame, arguments.rebuild)[0])
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
