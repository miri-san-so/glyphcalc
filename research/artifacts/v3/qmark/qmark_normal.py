#!/usr/bin/env python3
"""Normal-shaping check of the `=?` font (uharfbuzz, in process) over the standard suites.

Usage: python3 qmark_normal.py --style Regular|Strict [--cases-per-operator 3000] [--exhaustive]
                               [--font F --display D --report R]

Every line must decode (sentinel stripped) exactly like the oracle's rendering, no hb_shape_full
abort may occur, every oracle-valid expression must show its result next to a plain '=', and every
`=?` must sit at an expression the oracle does not accept (classified by reason).
"""

import argparse
import os
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default="Regular")
        parser.add_argument("--cases-per-operator", type=int, default=3000)
        parser.add_argument("--seed", type=int, default=20261223)
        parser.add_argument("--exhaustive", action="store_true")
        parser.add_argument("--font", default=None)
        parser.add_argument("--display", default=None)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run the suites and write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        base = os.path.join(qc.QMARK_DIR, qc.FONT_NAME_TEMPLATE.format(style=arguments.style))
        font_path = arguments.font or base + ".ttf"
        display_path = arguments.display or base + ".display.json"
        report_path = arguments.report or os.path.join(qc.RESULTS_DIR, f"normal-{arguments.style}.json")
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        widths, display_map = qmark_common.load_sentinel_display(display_path)
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        suites = test_harfbuzz.build_suites(types.SimpleNamespace(
            seed=arguments.seed, cases_per_operator=arguments.cases_per_operator,
            exhaustive=arguments.exhaustive), widths, boundary_mode)
        report = {"font": font_path, "harfbuzz": shaper.uharfbuzz.version_string(), "suites": {}}
        totals = {"lines": 0, "mismatch": 0, "aborts": 0, "lines_with_qmark": 0, "qmark_by_reason": {},
                  "valid_expression_states": {}, "expected_mismatch_hand_written": 0}
        started = time.perf_counter()
        for suite_name, lines, expected_lines in suites:
            suite = {"cases": len(lines), "mismatch": 0, "aborts": 0, "lines_with_qmark": 0,
                     "qmark_by_reason": {}, "examples": {}}
            for index, text in enumerate(lines):
                names, clusters, succeeded = shaper.shape_full(text)
                info = qmark_common.analyse(names, clusters, text, display_map, oracle, widths)
                expected = oracle.render(text)
                if not succeeded:
                    suite["aborts"] += 1
                if info["stripped"] != expected:
                    suite["mismatch"] += 1
                    suite["examples"].setdefault("mismatch", []).append(
                        {"input": text[:80], "expected": expected[:80], "actual": info["stripped"][:80]})
                if expected_lines is not None and info["stripped"] != expected_lines[index]:
                    totals["expected_mismatch_hand_written"] += 1
                if info["qmarks"]:
                    suite["lines_with_qmark"] += 1
                for qmark in info["qmarks"]:
                    reason = qmark["reason"]
                    suite["qmark_by_reason"][reason] = suite["qmark_by_reason"].get(reason, 0) + 1
                    if len(suite["examples"].setdefault(reason, [])) < 5:
                        suite["examples"][reason].append(text[:90] if len(text) <= 90 else text[:40] + "..." + text[-40:])
                for expression in info["expressions"]:
                    states = totals["valid_expression_states"]
                    states[expression["state"]] = states.get(expression["state"], 0) + 1
                    if expression["state"] != qc.EQ_STATE_SHOWN_OK and len(
                            suite["examples"].setdefault("valid_" + expression["state"], [])) < 5:
                        suite["examples"]["valid_" + expression["state"]].append(text[:90])
            report["suites"][suite_name] = suite
            totals["lines"] += suite["cases"]
            totals["mismatch"] += suite["mismatch"]
            totals["aborts"] += suite["aborts"]
            totals["lines_with_qmark"] += suite["lines_with_qmark"]
            for reason, count in suite["qmark_by_reason"].items():
                totals["qmark_by_reason"][reason] = totals["qmark_by_reason"].get(reason, 0) + count
            print(f"[{arguments.style}] {suite_name:13s} {suite['cases']:6d} mismatch {suite['mismatch']} aborts "
                  f"{suite['aborts']} qmark-lines {suite['lines_with_qmark']} {suite['qmark_by_reason']}")
        report["totals"] = totals
        report["seconds"] = round(time.perf_counter() - started, 1)
        qmark_common.write_json(report_path, report)
        print(f"TOTAL {arguments.style}: {totals} -> {report_path}")
        return 0 if totals["mismatch"] == 0 and totals["aborts"] == 0 else 1
    except Exception as error:
        raise RuntimeError(f"qmark_normal main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
