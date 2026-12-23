#!/usr/bin/env python3
"""Check the proof's display-map trust base on the glyphs the proof actually ends on.

Usage:
    python3 check_display_outlines.py --proof-dir ../proof --ttf FONT.ttf --display FONT.display.json \
        --width 3 [--frame 3] --out results/outlines_X.json

The prover decodes final glyphs through the build's display map (*.display.json), never through
outlines. This script collects every glyph that can appear in a final buffer of any shape of the
slice (from the symbolic runs) and checks, from the TTF alone, that each one DRAWS what the map says:

- a glyph whose display text is one character c must have the same resolved outline (glyf
  coordinates, contour ends) and the same advance width as the font's cmap glyph for c;
- a glyph whose display text is empty must draw nothing (no contours, no components);
- anything else (a multi-character or unknown display) is reported.

Every exception fails the run (exit 2); any mismatch exits 1.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import review_common  # noqa: E402

UNDERBAR_SUFFIX = ".underbar"


def outline_of(glyf_table, glyph_name):
    """Return (coordinates tuple, contour end tuple) of a glyph with components resolved.

    Args:
        glyf_table: fontTools glyf table.
        glyph_name: glyph name.
    """
    try:
        glyph = glyf_table[glyph_name]
        if glyph.numberOfContours == 0:
            return (), ()
        coordinates, ends, _flags = glyph.getCoordinates(glyf_table)
        return tuple(tuple(point) for point in coordinates), tuple(ends)
    except Exception as error:
        raise RuntimeError(f"outline_of({glyph_name}) failed: {error}") from error


def is_marked_result(glyf_table, glyph_name, reference):
    """Return True if the glyph is exactly [reference at (0, 0), the result underbar] (RT1-6 marking).

    Args:
        glyf_table: fontTools glyf table.
        glyph_name: glyph name.
        reference: cmap glyph name of the displayed character.
    """
    try:
        glyph = glyf_table[glyph_name]
        if not glyph.isComposite() or len(glyph.components) != 2:
            return False
        first, second = glyph.components
        return (first.glyphName == reference and (first.x, first.y) == (0, 0)
                and second.glyphName.endswith(UNDERBAR_SUFFIX))
    except Exception as error:
        raise RuntimeError(f"is_marked_result({glyph_name}) failed: {error}") from error


def main(argv=None):
    """Collect final glyphs, compare outlines, write the report.

    Args:
        argv: argument list.
    """
    try:
        from fontTools.ttLib import TTFont

        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--proof-dir", default=review_common.DEFAULT_PROOF_DIR)
        parser.add_argument("--ttf", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--width", type=int, required=True)
        parser.add_argument("--frame", type=int)
        parser.add_argument("--out", required=True)
        arguments = parser.parse_args(argv)
        gsub_model, mdd, spec, prove_addsub = review_common.load_proof_package(arguments.proof_dir)
        model = review_common.reachable_model_class(gsub_model)(arguments.ttf)
        display_map = prove_addsub.load_display(arguments.display)
        final_glyphs = set()
        for shape in spec.slice_shapes(arguments.width, arguments.frame):
            manager = mdd.MddManager(shape.variable_count)
            for path in model.shape_symbolic(manager, shape.items()):
                for cell in path.cells:
                    final_glyphs.update(cell)
        font = TTFont(arguments.ttf)
        glyf_table = font["glyf"]
        metrics = font["hmtx"].metrics
        cmap = font.getBestCmap()
        checked, problems, by_text, marked_results = 0, [], {}, 0
        for glyph_id in sorted(final_glyphs):
            glyph_name = model.glyph_order[glyph_id]
            text = prove_addsub.display_text(model, display_map, glyph_id)
            by_text.setdefault(text, []).append(glyph_name)
            outline = outline_of(glyf_table, glyph_name)
            checked += 1
            if text == "":
                if outline != ((), ()):
                    problems.append({"glyph": glyph_name, "display": text, "issue": "draws something"})
            elif len(text) == 1:
                reference = cmap.get(ord(text))
                if reference is None:
                    problems.append({"glyph": glyph_name, "display": text, "issue": "no cmap glyph"})
                elif text == " ":
                    if outline != ((), ()) or metrics[glyph_name][0] != metrics[reference][0]:
                        problems.append({"glyph": glyph_name, "display": text, "issue": "space differs"})
                elif metrics[glyph_name][0] != metrics[reference][0]:
                    problems.append({"glyph": glyph_name, "display": text, "reference": reference,
                                     "issue": "advance differs from the cmap glyph"})
                elif outline == outline_of(glyf_table, reference):
                    pass
                elif is_marked_result(glyf_table, glyph_name, reference):
                    marked_results += 1
                else:
                    problems.append({"glyph": glyph_name, "display": text, "reference": reference,
                                     "issue": "outline differs from the cmap glyph"})
            else:
                problems.append({"glyph": glyph_name, "display": text, "issue": "multi-character display"})
        summary = {"ttf": os.path.abspath(arguments.ttf), "width": arguments.width, "frame": arguments.frame,
                   "final_glyphs": checked, "marked_results_digit_plus_underbar": marked_results,
                   "problems": problems,
                   "display_texts": {text: len(names) for text, names in sorted(by_text.items())}}
        os.makedirs(os.path.dirname(os.path.abspath(arguments.out)), exist_ok=True)
        with open(arguments.out, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({key: value for key, value in summary.items() if key != "problems"}, ensure_ascii=False))
        print(json.dumps(problems[:10], ensure_ascii=False))
        return 0 if not problems else 1
    except Exception as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
