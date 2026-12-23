#!/usr/bin/env python3
"""Forced-abort sweep of the `=?` font (adapts glyphcalc/tests/test_abort_safety.py).

Usage: python3 qmark_abort.py --style Regular|Strict [--sweep 600] [--font F --display D] [--report R]
                              [--baseline]   # run the same sweep on the unpatched font (signal = none)

Per aborted shaping the line is classified CORRECT / NO RESULT / PARTIAL / WRONG after the `=?`
marker is stripped (an expression with `=?` counts as showing no result, nothing else changes).
In addition every oracle-valid expression is classified by its '=' glyph: no result with `=?`
(signal), no result with a bare '=', result with a plain '=', result with `=?` (inconsistent), or
a plain eqShown '=' without a result (misleading; must not happen).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_abort_safety as abort  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402


SHORT_BODIES = ("1+1=", "129+871=", "3-5=", "12\u00d79=", "17/5=", "7\u00f70=", "99+99= 5-7=", "3\u00d77=")


PACKED_UNITS = (("1+1= ", 6), ("1+1= ", 30), ("3-5= ", 12), ("12\u00d79= ", 8), ("17/5= ", 10),
                ("1+1= 3-5= 2\u00d73= 7/2= ", 6))


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default="Regular")
        parser.add_argument("--sweep", type=int, default=abort.DEFAULT_SWEEP)
        parser.add_argument("--font", default=None)
        parser.add_argument("--display", default=None)
        parser.add_argument("--report", default=None)
        parser.add_argument("--baseline", action="store_true")
        parser.add_argument("--packed", action="store_true", help="packed multi-expression lines (TAG-partial aborts)")
        parser.add_argument("--short", action="store_true",
                            help="short lines only, sweeping every burner count up to the maximum (reaches TAG)")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def sweep_line(shaper, burner_font, display_map, oracle, widths, text, sweep_count):
    """Sweep the abort point through the pipeline for one line.

    Args:
        shaper: HarfBuzzShaper.
        burner_font: uharfbuzz.Font with burner passes.
        display_map: sentinel display map.
        oracle: testlib.Oracle.
        widths: OperandWidths.
        text: input line.
        sweep_count: burner counts tested above the largest abort-free count.
    """
    try:
        burner_limit = 2 ** abort.BURNER_GROUP_COUNT - 1

        def run(burner_count):
            """Shape with ``burner_count`` burners; return (succeeded, analysis)."""
            try:
                names, clusters, succeeded = shaper.shape_full(text, abort.burner_features(burner_count), font=burner_font)
                return succeeded, qmark_common.analyse(names, clusters, text, display_map, oracle, widths), names
            except Exception as inner_error:
                raise RuntimeError(f"run({burner_count}) failed: {inner_error}") from inner_error

        low, high = 0, burner_limit
        if not run(low)[0]:
            raise RuntimeError(f"{text!r} aborts even without burners")
        if run(high)[0]:
            raise RuntimeError(f"{text!r}: burners do not exhaust the budget")
        while high - low > 1:
            middle = (low + high) // 2
            if run(middle)[0]:
                low = middle
            else:
                high = middle
        counts = {qc.OUTCOME_CORRECT: 0, qc.OUTCOME_NO_RESULT: 0, qc.OUTCOME_PARTIAL: 0, qc.OUTCOME_WRONG: 0}
        states = {}
        bare_where = {"untouched": 0, "tagged_other": 0}
        bare_before_eq = {}
        wrong_examples = []
        aborted = 0
        for burner_count in range(high, min(burner_limit, high + sweep_count) + 1):
            succeeded, info, names = run(burner_count)
            if succeeded:
                continue
            aborted += 1
            outcome = qmark_common.classify_stripped(info["stripped"], text, oracle)
            counts[outcome] += 1
            if outcome == qc.OUTCOME_WRONG and len(wrong_examples) < 5:
                wrong_examples.append({"burners": burner_count, "shown": info["stripped"][:200]})
            for expression in info["expressions"]:
                if expression["shown"] and expression["state"] == qc.EQ_STATE_SHOWN_OK:
                    key = "result_with_plain_equal"
                else:
                    key = expression["state"]
                states[key] = states.get(key, 0) + 1
                if key == qc.EQ_STATE_BARE:
                    bare_where["tagged_other" if info["touched"] else "untouched"] += 1
                    index_eq = next((position for position, name in enumerate(names) if name == "equal"), None)
                    if index_eq is not None and index_eq > 0:
                        before = names[index_eq - 1]
                        bare_before_eq[before] = bare_before_eq.get(before, 0) + 1
        clean = run(low)
        return {"input": text, "largest_abort_free_burners": low,
                "clean_outcome": qmark_common.classify_stripped(clean[1]["stripped"], text, oracle),
                "clean_qmarks": len(clean[1]["qmarks"]), "aborted_runs": aborted,
                "outcomes_after_abort": counts, "expression_states": states, "bare_equal_where": bare_where,
                "bare_equal_glyph_before": bare_before_eq, "wrong_examples": wrong_examples}
    except Exception as error:
        raise RuntimeError(f"sweep_line({text[:40]!r}) failed: {error}") from error


def main(argv=None):
    """Run the sweep and write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        directory = qc.BASELINE_DIR if arguments.baseline else qc.QMARK_DIR
        base = os.path.join(directory, qc.FONT_NAME_TEMPLATE.format(style=arguments.style))
        font_path = arguments.font or base + ".ttf"
        display_path = arguments.display or base + ".display.json"
        label = ("baseline-" if arguments.baseline else "qmark-") + arguments.style + ("-short" if arguments.short else "") + ("-packed" if arguments.packed else "")
        report_path = arguments.report or os.path.join(qc.RESULTS_DIR, f"abort-{label}.json")
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        if arguments.baseline:
            widths, display_map = testlib.load_display_map(display_path)
        else:
            widths, display_map = qmark_common.load_sentinel_display(display_path)
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        burner_font = shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(abort.build_burner_font(font_path)))
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        totals = {qc.OUTCOME_CORRECT: 0, qc.OUTCOME_NO_RESULT: 0, qc.OUTCOME_PARTIAL: 0, qc.OUTCOME_WRONG: 0}
        state_totals = {}
        bare_totals = {"untouched": 0, "tagged_other": 0}
        results = []
        clean_failures = 0
        if arguments.packed:
            lines = [(prefix + unit * count).ljust(abort.MINIMUM_LINE_LENGTH) for unit, count in PACKED_UNITS]
            arguments.sweep = 2 ** abort.BURNER_GROUP_COUNT
        elif arguments.short:
            lines = [(prefix + body).ljust(abort.MINIMUM_LINE_LENGTH) for body in SHORT_BODIES]
            arguments.sweep = 2 ** abort.BURNER_GROUP_COUNT
        else:
            lines = abort.test_lines(widths, prefix)
        for text in lines:
            summary = sweep_line(shaper, burner_font, display_map, oracle, widths, text, arguments.sweep)
            results.append(summary)
            for outcome, count in summary["outcomes_after_abort"].items():
                totals[outcome] += count
            for state, count in summary["expression_states"].items():
                state_totals[state] = state_totals.get(state, 0) + count
            for where, count in summary["bare_equal_where"].items():
                bare_totals[where] += count
            if summary["clean_outcome"] != qc.OUTCOME_CORRECT or summary["clean_qmarks"]:
                clean_failures += 1
            print(f"[abort {label}] {text.strip()[:36]:36s} aborted {summary['aborted_runs']:4d} "
                  f"{summary['outcomes_after_abort']} {summary['expression_states']}", flush=True)
        no_result = state_totals.get(qc.EQ_STATE_SIGNAL, 0) + state_totals.get(qc.EQ_STATE_BARE, 0) \
            + state_totals.get(qc.EQ_STATE_SHOWN_NO_RESULT, 0)
        report = {"font": font_path, "label": label, "harfbuzz": shaper.uharfbuzz.version_string(),
                  "sweep_per_line": arguments.sweep, "aborted_runs_total": sum(totals.values()),
                  "outcomes_after_abort": totals, "expression_states": state_totals,
                  "expressions_without_result": no_result,
                  "signal_coverage": None if not no_result else round(state_totals.get(qc.EQ_STATE_SIGNAL, 0) / no_result, 4),
                  "bare_equal_where": bare_totals, "lines_wrong_or_marked_without_abort": clean_failures,
                  "lines": results}
        qmark_common.write_json(report_path, report)
        print(f"ABORT {label}: {report['aborted_runs_total']} aborted shapings {totals}; "
              f"expression states {state_totals}; signal coverage {report['signal_coverage']}; "
              f"bare '=' where {bare_totals} -> {report_path}")
        return 0 if totals[qc.OUTCOME_WRONG] == 0 and clean_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"qmark_abort main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
