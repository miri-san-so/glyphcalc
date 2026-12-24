#!/usr/bin/env python3
"""Differential abort check for GSUB compaction on the real engines (research/v3-compact.md, part A).

Usage:
    python3 research/artifacts/v3/compact/diff_engines.py --base B.ttf --base-display B.display.json
        --test T.ttf --test-display T.display.json [--style Regular] [--versions 2.6.4,...] [--samples 24]
        [--jobs 3] [--report PATH]

For every engine version (the rt4probe budget-override builds of tests/test_abort_engines.py), every line of
that test's abort corpus (plain, and ss02 for the division lines), and both fonts:
    prefix costs  the ops used with only the first k lookups of rlig (k = 0..n) must be equal: the op
                  budget is spent lookup by lookup exactly as before;
    cut shapings  the budgets test_abort_engines plans (every op of SEAL / REVEAL / REVEAL_EQ, --samples
                  evenly spaced ops in every other charging lookup) are shaped with both fonts, and the
                  success flag, ops used, glyph names and clusters must be identical.
Identical results at every planned cut mean the compacted font aborts exactly like the shipped one there,
so the D51 / D55a / D57 verdicts of the shipped font (0 WRONG, 0 MISLEADING, 0 FALSE_MARK) carry over.
Exit status 1 on any difference.
"""

import argparse
import concurrent.futures
import json
import os
import sys
import time

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR))))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import test_abort_engines as engines  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

STYLE_BOUNDARY = {constants.STYLE_REGULAR: constants.BOUNDARY_LOOSE, constants.STYLE_STRICT: constants.BOUNDARY_STRICT}
EXAMPLES_KEPT = 6
FEATURE_PLAIN = ""


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--base", required=True)
        parser.add_argument("--base-display", required=True)
        parser.add_argument("--test", required=True)
        parser.add_argument("--test-display", required=True)
        parser.add_argument("--style", choices=list(STYLE_BOUNDARY), default=constants.STYLE_REGULAR)
        parser.add_argument("--versions", default=",".join(engines.VERSIONS))
        parser.add_argument("--samples", type=int, default=engines.DEFAULT_SAMPLES)
        parser.add_argument("--jobs", type=int, default=3)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def compare_version(task):
    """Compare both fonts on one engine version and one feature setting; return a summary dict.

    Args:
        task: dict with version, probe, features, lines, lookup names, samples and both fonts' prefix copies.
    """
    try:
        probe, features, lines = task["probe"], task["features"], task["lines"]
        summary = {"version": task["version"], "features": features or "plain", "lines": len(lines),
                   "cut_shapings": 0, "cost_differences": 0, "cut_differences": 0, "examples": []}
        prefix_results = {}
        for label in ("base", "test"):
            prefix_results[label] = [engines.run_probe(probe, path, [(text, engines.UNLIMITED) for text in lines],
                                                       features) for path in task[f"{label}_prefix_fonts"]]
        for line_index, text in enumerate(lines):
            costs = {label: [prefix_results[label][count][line_index][1]
                             for count in range(len(task[f"{label}_prefix_fonts"]))] for label in ("base", "test")}
            if costs["base"] != costs["test"]:
                summary["cost_differences"] += 1
                if len(summary["examples"]) < EXAMPLES_KEPT:
                    summary["examples"].append({"text": text[:80], "kind": "prefix costs",
                                                "base": costs["base"], "test": costs["test"]})
            plan = engines.plan_budgets(costs["base"], task["lookup_names"], task["samples"], False)
            cases = [(text, budget) for budget, _name in plan]
            base_shapes = engines.run_probe(probe, task["base"], cases, features)
            test_shapes = engines.run_probe(probe, task["test"], cases, features)
            summary["cut_shapings"] += len(cases)
            for (budget, name), base_shape, test_shape in zip(plan, base_shapes, test_shapes):
                if base_shape != test_shape:
                    summary["cut_differences"] += 1
                    if len(summary["examples"]) < EXAMPLES_KEPT:
                        summary["examples"].append({"text": text[:80], "kind": "cut", "budget": budget,
                                                    "lookup": name})
        return summary
    except Exception as error:
        raise RuntimeError(f"compare_version({task['version']}) failed: {error}") from error


def main(argv=None):
    """Run every version and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        started = time.perf_counter()
        boundary_mode = STYLE_BOUNDARY[arguments.style]
        max_digits, _display = testlib.load_display_map(arguments.base_display)
        top_level, tier1_digits = testlib.build_options(arguments.base_display)[:2]
        if testlib.build_options(arguments.test_display)[0] != top_level:
            raise RuntimeError("the two fonts have different lookup lists")
        has_qmark = testlib.has_qmark(testlib.load_display_map(arguments.base_display)[1])
        lines = engines.corpus(max_digits, boundary_mode, tier1_digits, has_qmark)
        division_lines = [text for text in lines if test_harfbuzz.is_division_line(text)]
        lookup_names = engines.rlig_lookup_names(False, arguments.base_display)
        base_prefix = engines.truncated_fonts(arguments.base, f"diff-base-{arguments.style}-{os.getpid()}",
                                              False, arguments.base_display)
        test_prefix = engines.truncated_fonts(arguments.test, f"diff-test-{arguments.style}-{os.getpid()}",
                                              False, arguments.test_display)
        tasks = []
        for version in arguments.versions.split(","):
            probe = engines.find_probe(version)
            if probe is None:
                raise RuntimeError(f"no probe for {version}")
            for features, feature_lines in ((FEATURE_PLAIN, lines),
                                            (engines.REMAINDER_FORM_FEATURE, division_lines)):
                tasks.append({"version": version, "probe": probe, "features": features, "lines": feature_lines,
                              "lookup_names": lookup_names, "samples": arguments.samples,
                              "base": arguments.base, "test": arguments.test,
                              "base_prefix_fonts": base_prefix, "test_prefix_fonts": test_prefix})
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            summaries = list(pool.map(compare_version, tasks))
        report = {"base": arguments.base, "test": arguments.test, "style": arguments.style, "runs": summaries,
                  "cut_shapings": sum(item["cut_shapings"] for item in summaries),
                  "cost_differences": sum(item["cost_differences"] for item in summaries),
                  "cut_differences": sum(item["cut_differences"] for item in summaries),
                  "seconds": round(time.perf_counter() - started, 1)}
        for item in summaries:
            print(f"{item['version']:>7} {item['features']:>5}: {item['lines']} lines, {item['cut_shapings']} cuts, "
                  f"cost diffs {item['cost_differences']}, cut diffs {item['cut_differences']}")
        print(f"TOTAL cuts {report['cut_shapings']}, cost differences {report['cost_differences']}, "
              f"cut differences {report['cut_differences']} ({report['seconds']} s)")
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(report, report_file, indent=1, ensure_ascii=False)
        return 0 if report["cost_differences"] == 0 and report["cut_differences"] == 0 else 1
    except Exception as error:
        raise RuntimeError(f"diff_engines main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
