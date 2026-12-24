#!/usr/bin/env python3
"""Build small-frame GlyphCalc fonts for the proof: the unchanged generator with W integer digits.

Usage:
    python3 research/artifacts/v3/proof/build_fonts.py --frames 3,4,5,8

Each font is glyphcalc/src/build_font.build_font(max_digits=N (20), addsub_digits=W, tier1_digits=None
or W1, variant_name="W<W>"[T<W1>]) written into research/artifacts/v3/proof/build/v3.0/W<W>[t<W1>]/
(git-ignored). Default is the v2 single-frame engine (tier1_digits=None); --tier1 W1 builds the v3.0 tiered engine. Only W changes: F = 8 fraction digits,
M = 4 chain operands, x and / with N = 20 are all as shipped. ``addsub_digits`` is an existing
parameter of the generator (the shipped fonts use W = 160), so glyphcalc/src is not modified.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import build_font  # noqa: E402  (glyphcalc/src/build_font.py)


def font_paths(frame, tier1=None):
    """Return (ttf path, display map path) of the small-frame font with W = frame.

    Args:
        frame: W.
        tier1: None for the v2 single-frame engine (tier1_digits=None), else W1 < W of a tiered build.
    """
    try:
        if tier1 is None:
            directory = pc.SMALL_FONT_DIR_TEMPLATE.format(width=frame)
            variant = pc.VARIANT_SINGLE_TEMPLATE.format(width=frame)
        else:
            directory = pc.TIERED_DIR_TEMPLATE.format(width=frame, tier1=tier1)
            variant = pc.VARIANT_TIERED_TEMPLATE.format(width=frame, tier1=tier1)
        basename = build_font.variant_basename(pc.SMALL_FONT_STYLE, variant)
        return os.path.join(directory, basename + ".ttf"), os.path.join(directory, basename + ".display.json")
    except Exception as error:
        raise RuntimeError(f"font_paths({frame}, {tier1}) failed: {error}") from error


def font_label(frame, tier1=None):
    """Return the result label of a small build, e.g. W3-v3.0 (single frame) or W3t1-v3.0 (tiered).

    Args:
        frame: W.
        tier1: None or W1.
    """
    try:
        if tier1 is None:
            return pc.SMALL_LABEL_TEMPLATE.format(width=frame)
        return pc.TIERED_LABEL_TEMPLATE.format(width=frame, tier1=tier1)
    except Exception as error:
        raise RuntimeError(f"font_label({frame}, {tier1}) failed: {error}") from error


def ensure_font(frame, rebuild=False, tier1=None):
    """Build the W = frame font unless it exists; return (ttf path, display map path).

    The engine is always explicit: tier1=None builds the v2 single frame (tier1_digits=None), an int
    builds the tiered engine with W1 = tier1, which must be smaller than W so both tiers exist.

    Args:
        frame: W.
        rebuild: build even when the files exist.
        tier1: None or W1.
    """
    try:
        if tier1 is not None and not 0 < tier1 < frame:
            raise ValueError(f"a tiered small frame needs 0 < W1 < W (got W1={tier1}, W={frame})")
        ttf_path, display_path = font_paths(frame, tier1)
        if rebuild or not (os.path.exists(ttf_path) and os.path.exists(display_path)):
            os.environ.setdefault(pc.SOURCE_DATE_EPOCH_VARIABLE, pc.SOURCE_DATE_EPOCH)
            variant = (pc.VARIANT_SINGLE_TEMPLATE.format(width=frame) if tier1 is None
                       else pc.VARIANT_TIERED_TEMPLATE.format(width=frame, tier1=tier1))
            build_font.build_font(max_digits=pc.constants.DEFAULT_MAX_DIGITS, output_dir=os.path.dirname(ttf_path),
                                  addsub_digits=frame, tier1_digits=tier1, variant_name=variant)
        return ttf_path, display_path
    except Exception as error:
        raise RuntimeError(f"ensure_font({frame}, {tier1}) failed: {error}") from error


def main(argv=None):
    """Build the requested frames.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frames", default="3", help="comma-separated W values")
        parser.add_argument("--rebuild", action="store_true")
        parser.add_argument("--tier1", type=int, default=None, help="W1 of a tiered build (W1 < W); default: v2 single frame")
        arguments = parser.parse_args(argv)
        for frame in (int(value) for value in arguments.frames.split(",")):
            print(ensure_font(frame, arguments.rebuild, arguments.tier1)[0])
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
