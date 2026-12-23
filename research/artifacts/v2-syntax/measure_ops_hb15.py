#!/usr/bin/env python3
"""Measure the HarfBuzz 12-15.1 ops a font's pipeline consumes, by burner calibration (D33 burner font).

ops(pipeline, line) = (B_neutral - B_line) x ops per burner pass, where B is the largest abort-free
burner count, B_neutral is measured on a neutral line of the same length (no expression, so the
pipeline costs almost nothing) and ops per burner pass = budget / B_neutral.

Usage: python3 measure_ops_hb15.py FONT.ttf [FONT2.ttf ...]
"""

import json
import sys

import syntax_constants  # noqa: F401  (adds glyphcalc/src and glyphcalc/tests to sys.path)
import testlib
import test_abort_safety

NEUTRAL_CHARACTER = "a"
HB_OPS_FACTOR = 4096
HB_OPS_MINIMUM = 65536
LINES = {
    "packed_200x_1+1=": "1+1= " * 200,
    "packed_100x_12+30=": "12+30= " * 100,
    "packed_100x_1.5+2.25=": "1.5+2.25= " * 100,
    "packed_100x_1+2+3+4=": "1+2+3+4= " * 100,
    "packed_100x_-3+5=": "-3+5= " * 100,
}


def largest_abort_free(shaper, burner_font, text):
    """Return the largest burner count that does not abort for ``text``.

    Args:
        shaper: testlib.HarfBuzzShaper.
        burner_font: uharfbuzz.Font of the burner copy.
        text: input line.
    """
    try:
        low, high = 0, 2 ** test_abort_safety.BURNER_GROUP_COUNT - 1
        if not shaper.shape_full(text, test_abort_safety.burner_features(low), font=burner_font)[2]:
            return -1
        while high - low > 1:
            middle = (low + high) // 2
            if shaper.shape_full(text, test_abort_safety.burner_features(middle), font=burner_font)[2]:
                low = middle
            else:
                high = middle
        return low
    except Exception as error:
        raise RuntimeError(f"largest_abort_free failed: {error}") from error


def measure_font(font_path):
    """Return {line label: estimated pipeline ops, per expression and as % of the budget}.

    Args:
        font_path: TTF path.
    """
    try:
        shaper = testlib.HarfBuzzShaper(font_path)
        burner_font = shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(test_abort_safety.build_burner_font(font_path)))
        results = {}
        for label, text in LINES.items():
            budget = max(HB_OPS_FACTOR * len(text), HB_OPS_MINIMUM)
            neutral = largest_abort_free(shaper, burner_font, NEUTRAL_CHARACTER * len(text))
            with_line = largest_abort_free(shaper, burner_font, text)
            ops_per_burner = budget / neutral
            pipeline_ops = (neutral - with_line) * ops_per_burner
            expressions = text.count("=")
            results[label] = {"budget": budget, "pipeline_ops": round(pipeline_ops),
                              "ops_per_expression": round(pipeline_ops / expressions),
                              "budget_percent": round(100 * pipeline_ops / budget, 1)}
        return results
    except Exception as error:
        raise RuntimeError(f"measure_font({font_path}) failed: {error}") from error


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(path)
        print(json.dumps(measure_font(path), indent=1))
