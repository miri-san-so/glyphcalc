#!/usr/bin/env python3
"""Where `=?` lands, by the lookup at the cut, on the v3.0 tiered engine (v3 item 2.8, D57 on v3-rc).

Reads the abort-sweep reports (test_abort_engines.py and test_abort_safety.py, run on a `=?` build) and prints,
per sweep, the per-'=' state totals and, per lookup at the cut, the states seen there (qmark_states_by_lookup).
Rows for the lookups the tiers added (EXPAND, UNHIDE, FETCH_1L..FETCH_4L) and the + / - passes (FETCH_1..FETCH_4,
NORMALIZE) are listed first, because the question is whether they open a bare-`=` gap after CONFIRM.

Usage:
    python3 research/artifacts/v3/qmark-v2/tiers_cut_table.py ENGINES_JSON [SAFETY_JSON ...] [--json OUT]
"""
import argparse
import json
import os
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "src"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))

import constants  # noqa: E402
import test_abort_safety  # noqa: E402

FAILURE_STATES = test_abort_safety.QMARK_FAILURES
GAP_STATES = test_abort_safety.QMARK_GAPS
FOCUS_LOOKUPS = (constants.LOOKUP_FETCH_PASSES + (constants.LOOKUP_EXPAND, constants.LOOKUP_UNHIDE)
                 + constants.LOOKUP_FETCH_LONG_PASSES + (constants.LOOKUP_NORMALIZE,))
STATE_KEY = "qmark_states"
BY_LOOKUP_KEY = "qmark_states_by_lookup"


def lookup_rows(by_lookup):
    """Return [(lookup, states, verdict)] with the focus lookups first, then the rest in report order.

    Args:
        by_lookup: dict lookup -> {state: count}.
    """
    try:
        names = [name for name in FOCUS_LOOKUPS if name in by_lookup]
        names += [name for name in by_lookup if name not in names]
        rows = []
        for name in names:
            states = by_lookup[name]
            if any(states.get(state) for state in FAILURE_STATES):
                verdict = "FAIL"
            elif any(states.get(state) for state in GAP_STATES):
                verdict = "gap (bare =)"
            else:
                verdict = "=? or plain = + full result"
            rows.append((name, states, verdict))
        return rows
    except Exception as error:
        raise RuntimeError(f"lookup_rows failed: {error}") from error


def sweeps_of(path):
    """Return [(label, summary)] of one report file (engines: every sweep; safety: the whole report).

    Args:
        path: report JSON path.
    """
    try:
        with open(path, encoding="utf-8") as report_file:
            report = json.load(report_file)
        if "sweeps" in report:
            return [(f"{sweep['version']} {sweep['font']}", sweep) for sweep in report["sweeps"]]
        return [(f"uharfbuzz {report.get('harfbuzz')} {report.get('label')}", report)]
    except Exception as error:
        raise RuntimeError(f"sweeps_of({path}) failed: {error}") from error


def main(argv=None):
    """Print the table and optionally write it as JSON; return 1 if any MISLEADING or FALSE_MARK.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("reports", nargs="+")
        parser.add_argument("--json", default=None)
        arguments = parser.parse_args(argv)
        output, failed = [], False
        for path in arguments.reports:
            for label, sweep in sweeps_of(path):
                if STATE_KEY not in sweep:
                    print(f"{label}: no `=?` states (not a `=?` font)")
                    continue
                totals = sweep[STATE_KEY]
                failures = sum(totals.get(state, 0) for state in FAILURE_STATES)
                failed = failed or bool(failures)
                rows = lookup_rows(sweep.get(BY_LOOKUP_KEY, {}))
                print(f"== {label}: totals {totals}")
                for name, states, verdict in rows:
                    print(f"   {name:16s} {verdict:28s} {states}")
                output.append({"sweep": label, "totals": totals,
                               "by_lookup": [{"lookup": name, "states": states, "verdict": verdict}
                                             for name, states, verdict in rows]})
        if arguments.json:
            with open(arguments.json, "w", encoding="utf-8") as json_file:
                json.dump(output, json_file, indent=1)
        print("MISLEADING / FALSE_MARK:", "FOUND" if failed else "0")
        return 1 if failed else 0
    except Exception as error:
        raise RuntimeError(f"tiers_cut_table main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
