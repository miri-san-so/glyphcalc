#!/usr/bin/env python3
"""Report which shapes of the slice reach the tier-overflow lookups (FETCH writes ovf1; EXPAND lengthens the buffer).

Usage:
    python3 research/artifacts/v3/proof/check_expand.py --shipped --width 8
    python3 research/artifacts/v3/proof/check_expand.py --frame 3 --tier1 1 --width 3

For every shape the line is shaped symbolically; after each rlig lookup the paths are inspected. A shape
"reaches ovf1" when some cell of some path holds the glyph ovf1 under a guard that is not FALSE after the
short FETCH passes; EXPAND's effect is the buffer length before and after it. This is how the proofs of
research/v3-proof.md state whether EXPAND (a Type 2 multiple substitution, 1 -> 141 glyphs) is exercised.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import gsub_model  # noqa: E402
import mdd  # noqa: E402
import spec  # noqa: E402
import build_fonts  # noqa: E402

FALSE = pc.NODE_FALSE


def inspect_shape(model, shape, ovf_glyph_id, names):
    """Return {shape, ovf1 reachable, buffer lengths before/after EXPAND} of one shape.

    Args:
        model: FontModel.
        shape: spec.Shape.
        ovf_glyph_id: glyph id of ovf1.
        names: {lookup index: pipeline name}.
    """
    try:
        manager = mdd.MddManager(shape.variable_count)
        seen = {"ovf1": False, "before": None, "after": None, "paths_after_expand": None}
        previous = {"lengths": None}

        def observer(lookup_index, paths):
            """Record ovf1 presence and the buffer lengths around EXPAND.

            Args:
                lookup_index: lookup just applied.
                paths: list of Path.
            """
            try:
                name = names.get(lookup_index)
                lengths = sorted({len(path.cells) for path in paths})
                if name == pc.constants.LOOKUP_EXPAND:
                    seen["before"], seen["after"] = previous["lengths"], lengths
                    seen["paths_after_expand"] = len(paths)
                if name is not None and name.startswith(pc.constants.LOOKUP_FETCH_PREFIX):
                    for path in paths:
                        for cell in path.cells:
                            if cell.get(ovf_glyph_id, FALSE) != FALSE:
                                seen["ovf1"] = True
                previous["lengths"] = lengths
            except Exception as error:
                raise RuntimeError(f"observer failed: {error}") from error

        model.shape_symbolic(manager, shape.items(), observer)
        return {"shape": shape.label(), "ovf1_reachable": seen["ovf1"], "buffer_before_expand": seen["before"],
                "buffer_after_expand": seen["after"], "paths_after_expand": seen["paths_after_expand"]}
    except Exception as error:
        raise RuntimeError(f"inspect_shape({shape.label()}) failed: {error}") from error


def main(argv=None):
    """Run the check on every shape of the slice and write results/expand_<font>_n<width>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frame", type=int)
        parser.add_argument("--tier1", type=int, default=None)
        parser.add_argument("--shipped", action="store_true")
        parser.add_argument("--width", type=int, required=True)
        parser.add_argument("--no-overflow", action="store_true")
        arguments = parser.parse_args(argv)
        if arguments.shipped:
            ttf_path, display_path, label = pc.SHIPPED_TTF_PATH, pc.SHIPPED_DISPLAY_PATH, pc.SHIPPED_LABEL
            overflow_width = None
        else:
            ttf_path, display_path = build_fonts.ensure_font(arguments.frame, tier1=arguments.tier1)
            label = build_fonts.font_label(arguments.frame, arguments.tier1)
            overflow_width = None if arguments.no_overflow else arguments.frame
        model = gsub_model.FontModel(ttf_path, display_path)
        names = model.pipeline_names()
        ovf_glyph_id = model.internal_ids[pc.GLYPH_TIER_OVERFLOW]
        reports = [inspect_shape(model, shape, ovf_glyph_id, names)
                   for shape in spec.slice_shapes(arguments.width, overflow_width, tuple(pc.OPERATOR_CHARS))]
        changed = [report["shape"] for report in reports
                   if report["buffer_before_expand"] != report["buffer_after_expand"]]
        reached = [report["shape"] for report in reports if report["ovf1_reachable"]]
        summary = {pc.KEY_FONT: label, pc.KEY_WIDTH: arguments.width, "shape_count": len(reports),
                   pc.KEY_OVF1_REACHABLE_SHAPES: len(reached), pc.KEY_EXPAND_LENGTH_CHANGES: len(changed),
                   "max_paths_after_expand": max(report["paths_after_expand"] or 0 for report in reports),
                   "tiered": pc.constants.LOOKUP_EXPAND in names.values(), "reports": reports}
        output = os.path.join(pc.RESULTS_DIR, f"expand_{label}_n{arguments.width}.json")
        with open(output, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1)
        print(json.dumps({key: value for key, value in summary.items() if key != "reports"}))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
