#!/usr/bin/env python3
"""Which over-limit expressions show `=?` and which stay a bare '=' (normal shaping, uharfbuzz).

Usage: python3 qmark_overlimit.py [--style Regular|Strict]
Each case class is shaped for several operand lengths; reported per class: lines with `=?`, lines
with a bare '=', and that nothing but the typed text is ever shown (a wrong number is impossible).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402


def case_classes(widths):
    """Return class name -> list of input bodies.

    Args:
        widths: OperandWidths.
    """
    try:
        wide, narrow = widths.addsub, int(widths)
        classes = {}
        for operator_name, operator_char in (("add", "+"), ("sub", "-")):
            classes[f"{operator_name} A>W"] = [f"{'7' * length}{operator_char}1=" for length in (wide + 1, wide + 2, 300, 1000)]
            classes[f"{operator_name} B>W"] = [f"1{operator_char}{'7' * length}=" for length in (wide + 1, wide + 2, 300, 1000)]
        classes["mul A>N"] = [f"{'7' * length}\u00d73=" for length in (narrow + 1, narrow + 2, 40, 300)]
        classes["mul B>N"] = [f"3\u00d7{'7' * length}=" for length in (narrow + 1, narrow + 2, 40, 300)]
        classes["div A>N"] = [f"{'7' * length}/3=" for length in (narrow + 1, narrow + 2, 40, 300)]
        classes["div B 2 digits"] = ["7/12=", "100/10=", "9/99="]
        classes["div by 0 (E)"] = ["7/0=", "0/0="]
        return classes
    except Exception as error:
        raise RuntimeError(f"case_classes failed: {error}") from error


def main(argv=None):
    """Run the classes and write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default="Regular")
        arguments = parser.parse_args(argv)
        base = os.path.join(qc.QMARK_DIR, qc.FONT_NAME_TEMPLATE.format(style=arguments.style))
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode) + " "
        widths, display_map = qmark_common.load_sentinel_display(base + ".display.json")
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(base + ".ttf")
        report = {}
        for name, bodies in case_classes(widths).items():
            counts = {"cases": 0, "with_qmark": 0, "bare_equal": 0, "mismatch": 0, "aborts": 0}
            for body in bodies:
                text = prefix + body
                names, clusters, succeeded = shaper.shape_full(text)
                info = qmark_common.analyse(names, clusters, text, display_map, oracle, widths)
                counts["cases"] += 1
                counts["aborts"] += 0 if succeeded else 1
                counts["mismatch"] += info["stripped"] != oracle.render(text)
                has_qmark = bool(info["qmarks"])
                counts["with_qmark"] += has_qmark
                counts["bare_equal"] += (not has_qmark) and info["stripped"] == text and body.endswith("=")
            report[name] = counts
            print(f"{name:16s} {counts}")
        qmark_common.write_json(os.path.join(qc.RESULTS_DIR, f"overlimit-{arguments.style}.json"), report)
        return 0
    except Exception as error:
        raise RuntimeError(f"qmark_overlimit main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
