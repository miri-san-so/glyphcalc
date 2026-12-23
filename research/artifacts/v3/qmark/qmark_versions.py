#!/usr/bin/env python3
"""The six HarfBuzz builds (2.6.4 .. 15.2.0): 200 lines against the oracle, then the packed family.

Usage: python3 qmark_versions.py [--style Regular|Strict] [--versions 2.6.4,...] [--report R]

Part 1: 200 lines (random per operator, edge/over-limit, RT1, multi-expression, text, noise) must
decode (`=?` stripped) exactly like the oracle on every version; `=?` positions are listed.
Part 2: the packed family of test_hb_versions (K repetitions of `1+1= ` ... up to 24000 chars):
per line CORRECT / NO RESULT / PARTIAL / WRONG after stripping, plus how many expressions show
`=?` versus a bare '=' (this is where HarfBuzz 2.6.4 silently refuses nested calls, D38).
"""

import argparse
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_hb_versions as hbv  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402

hbv.hb_constants.BIN_DIR = os.path.dirname(qc.HB_BIN_TEMPLATE.format(version="x"))
LINE_COUNT = 200


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default="Regular")
        parser.add_argument("--versions", default=",".join(qc.HB_VERSIONS))
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def select_lines(widths, boundary_mode):
    """Return the 200 lines of part 1.

    Args:
        widths: OperandWidths.
        boundary_mode: loose or strict.
    """
    try:
        suites = test_harfbuzz.build_suites(types.SimpleNamespace(seed=7, cases_per_operator=30, exhaustive=False),
                                            widths, boundary_mode)
        source = testlib.make_random_source(99)
        chosen = []
        quotas = {"edge": 40, "rt1": 20, "multi": 15, "text": 10, "noise": 10, "guard": 15}
        for suite_name, lines, _expected in suites:
            if suite_name in quotas:
                chosen += source.sample(lines, min(quotas[suite_name], len(lines)))
        rest = [text for name, lines, _expected in suites if name not in quotas for text in lines]
        chosen += source.sample(rest, LINE_COUNT - len(chosen))
        return chosen
    except Exception as error:
        raise RuntimeError(f"select_lines failed: {error}") from error


def analyse_shaped(shaped, lines, display_map, oracle, widths):
    """Return per-line analyses of driver output.

    Args:
        shaped: driver output [(ok, names, clusters)].
        lines: input lines.
        display_map: sentinel display map.
        oracle: testlib.Oracle.
        widths: OperandWidths.
    """
    try:
        return [qmark_common.analyse(names, clusters, text, display_map, oracle, widths)
                for text, (_ok, names, clusters) in zip(lines, shaped)]
    except Exception as error:
        raise RuntimeError(f"analyse_shaped failed: {error}") from error


def main(argv=None):
    """Run both parts on every version and write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        base = os.path.join(qc.QMARK_DIR, qc.FONT_NAME_TEMPLATE.format(style=arguments.style))
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        widths, display_map = qmark_common.load_sentinel_display(base + ".display.json")
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        lines = select_lines(widths, boundary_mode)
        packed = hbv.packed_lines(testlib.make_random_source(31), widths)
        os.makedirs(qc.SCRATCH_DIR, exist_ok=True)
        report = {"style": arguments.style, "lines": len(lines), "packed_lines": len(packed), "versions": {}}
        for version in arguments.versions.split(","):
            reported, shaped, _stderr = hbv.run_driver(version, base + ".ttf", lines, qc.SCRATCH_DIR)
            analyses = analyse_shaped(shaped, lines, display_map, oracle, widths)
            mismatches = [text for text, info in zip(lines, analyses) if info["stripped"] != oracle.render(text)]
            aborts = sum(1 for ok, _n, _c in shaped if not ok)
            reasons = {}
            for info in analyses:
                for qmark in info["qmarks"]:
                    reasons[qmark["reason"]] = reasons.get(qmark["reason"], 0) + 1
            _, packed_shaped, _ = hbv.run_driver(version, base + ".ttf", packed, qc.SCRATCH_DIR)
            outcomes = {qc.OUTCOME_CORRECT: 0, qc.OUTCOME_NO_RESULT: 0, qc.OUTCOME_PARTIAL: 0, qc.OUTCOME_WRONG: 0}
            states = {}
            line_notes = []
            for text, (ok, names, clusters) in zip(packed, packed_shaped):
                info = qmark_common.analyse(names, clusters, text, display_map, oracle, widths)
                outcome = qmark_common.classify_stripped(info["stripped"], text, oracle)
                outcomes[outcome] += 1
                line_states = {}
                for expression in info["expressions"]:
                    line_states[expression["state"]] = line_states.get(expression["state"], 0) + 1
                    states[expression["state"]] = states.get(expression["state"], 0) + 1
                if outcome != qc.OUTCOME_CORRECT or not ok:
                    line_notes.append({"input_head": text[:30], "chars": len(text), "hb_ok": ok, "outcome": outcome,
                                       "states": line_states})
            report["versions"][version] = {
                "reported": reported, "part1_lines": len(lines), "part1_aborts": aborts,
                "part1_mismatch_vs_oracle": len(mismatches), "part1_mismatch_examples": mismatches[:5],
                "part1_qmark_by_reason": reasons, "packed_outcomes": outcomes, "packed_expression_states": states,
                "packed_not_correct_lines": line_notes[:40], "packed_not_correct_count": len(line_notes)}
            print(f"[{arguments.style} hb {reported}] part1 mismatch {len(mismatches)}/{len(lines)} aborts {aborts} "
                  f"qmarks {reasons} | packed {outcomes} states {states}", flush=True)
        report_path = arguments.report or os.path.join(qc.RESULTS_DIR, f"versions-{arguments.style}.json")
        qmark_common.write_json(report_path, report)
        wrong = sum(entry["packed_outcomes"][qc.OUTCOME_WRONG] + entry["part1_mismatch_vs_oracle"]
                    for entry in report["versions"].values())
        print(f"VERSIONS {arguments.style}: wrong/mismatch total {wrong} -> {report_path}")
        return 0 if wrong == 0 else 1
    except Exception as error:
        raise RuntimeError(f"qmark_versions main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
