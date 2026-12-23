#!/usr/bin/env python3
"""Exhaustive abort-point sweep with the real budget accounting of each HarfBuzz version (RT4-B).

For each line and engine version: shape once with an unlimited budget to get the total cost C, then
shape again with every budget b = C-1, C-2, ..., 0 (or every STRIDE-th one for costly lines) and
classify each output as the D37 abort test does (correct / no_result / partial / WRONG).

Unlike tests/test_abort_safety.py (uharfbuzz 15.0 only, burner passes in front of the program, ~600
coarse steps) this puts the abort at EVERY op of the real pipeline, on all six engine versions, so it
also tests the engines whose abort semantics differ: <= 11.x (an exhausted nested call is refused,
every lookup keeps running) and >= 15.2 (after an abort NO later lookup runs, Type 8 included).

Usage: python3 sweep_budget.py [--versions 15.2.0,14.2.1] [--style Regular] [--lines default|grid|all]
                               [--max-shapes 40000] [--features ss01] [--report out.json]
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt4lib  # noqa: E402

DEFAULT_MAX_SHAPES = 40000
EXAMPLES_PER_CLASS = 6
NINES = "9" * 20
POWER = "1" + "0" * 19
DEFAULT_LINES = (
    "129+871=", "1+1=", "3-5=", "17/5=", "7\u00f70=", "12\u00d79=", "512*512=",
    f"{NINES}+{NINES}=", f"1-{NINES}=", f"{NINES}\u00d7{NINES}=", f"9\u00d7{'9' * 11}=",
    "129+871= 3-5= 12\u00d79= 17/5=",
    f"{NINES}\u00d7{NINES}= 17/5=",
    "45\u00d767= 891\u00d7234= 5678*9012= 1+1=",
)
GRID_LINES = (
    f"{NINES}\u00d7{NINES}= {'9' * 170}+1= 17/5=",
    "3\u00d77= 45\u00d767= 891\u00d7234= 5678*9012=",
    f"{POWER}\u00d7{POWER}= 2-3= 99*99=",
)


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--versions", default=",".join(rt4lib.VERSIONS))
        parser.add_argument("--style", default=rt4lib.STYLE_REGULAR)
        parser.add_argument("--lines", default="default", choices=("default", "grid", "all"))
        parser.add_argument("--max-shapes", type=int, default=DEFAULT_MAX_SHAPES,
                            help="budgets tried per line (all of them if the cost is lower)")
        parser.add_argument("--features", default=None)
        parser.add_argument("--limit", default="ops", choices=("ops", "len"),
                            help="which budget to sweep: max_ops (default) or max_len (output growth cap)")
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def budgets_for(cost, max_shapes):
    """Return the budgets to try for a line of total cost ``cost``: all, or a dense tail plus a stride.

    Args:
        cost: ops used by the unlimited shaping.
        max_shapes: cap on the number of budgets.
    """
    try:
        if cost <= max_shapes:
            return list(range(cost - 1, -1, -1))
        tail = max_shapes // 2
        stride = max(1, (cost - tail) // (max_shapes - tail))
        return list(range(cost - 1, cost - 1 - tail, -1)) + list(range(cost - 1 - tail, -1, -stride))
    except Exception as error:
        raise RuntimeError(f"budgets_for failed: {error}") from error


def sweep_line(version, style, judge, text, max_shapes, features, limit="ops"):
    """Sweep one line on one engine; return a summary dict.

    Args:
        version: HarfBuzz version.
        style: font style.
        judge: rt4lib.Judge.
        text: input line.
        max_shapes: budgets per line.
        features: feature string or None.
        limit: "ops" sweeps max_ops; "len" sweeps max_len from the output length down to the input length.
    """
    try:
        full = rt4lib.run_probe(version, style, [(text, rt4lib.UNLIMITED_OPS, rt4lib.UNLIMITED_OPS)], features)[0]
        full_outcome, _ = judge.classify(full, text)
        if limit == "len":
            cost = len(full.names) + 1
            budgets = [budget for budget in budgets_for(cost, max_shapes) if budget >= len(text)]
            cases = [(text, rt4lib.UNLIMITED_OPS, budget) for budget in budgets]
        else:
            cost = full.ops_used
            budgets = budgets_for(cost, max_shapes)
            cases = [(text, budget, rt4lib.UNLIMITED_OPS) for budget in budgets]
        shaped = rt4lib.run_probe(version, style, cases, features)
        counts = {}
        examples = {}
        for budget, result in zip(budgets, shaped):
            outcome, seen = judge.classify(result, text)
            counts[outcome] = counts.get(outcome, 0) + 1
            bucket = examples.setdefault(outcome, [])
            if outcome != rt4lib.OUTCOME_NO_RESULT and len(bucket) < EXAMPLES_PER_CLASS:
                bucket.append({"budget": budget, "status": result.status, "seen": seen[:200]})
        return {"version": version, "text": text[:120], "cost": cost, "unlimited": full_outcome,
                "shapes": len(budgets), "counts": counts, "examples": examples}
    except Exception as error:
        raise RuntimeError(f"sweep_line({version}, {text[:40]!r}) failed: {error}") from error


def main(argv=None):
    """Run the sweep and print one summary line per (version, line).

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        judge = rt4lib.Judge(arguments.style)
        lines = {"default": DEFAULT_LINES, "grid": GRID_LINES, "all": DEFAULT_LINES + GRID_LINES}[arguments.lines]
        report = []
        for version in arguments.versions.split(","):
            for text in lines:
                summary = sweep_line(version, arguments.style, judge, text, arguments.max_shapes, arguments.features,
                                     arguments.limit)
                report.append(summary)
                wrong = summary["counts"].get(rt4lib.OUTCOME_WRONG, 0)
                print(f"{version:7} cost={summary['cost']:7} shapes={summary['shapes']:6} WRONG={wrong:6} "
                      f"{summary['counts']} {text[:50]!r}", flush=True)
                for example in summary["examples"].get(rt4lib.OUTCOME_WRONG, [])[:2]:
                    print(f"        e.g. budget {example['budget']}: {example['seen'][:110]!r}", flush=True)
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1, ensure_ascii=False)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
