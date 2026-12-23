#!/usr/bin/env python3
"""Forced-abort sweep (D33/D37) and Apple CoreText check of a v2-syntax prototype font.

Usage:
    python3 verify_v2syntax.py --preset full [--boundary loose|strict] [--sweep 300] [--coretext-random 1500]

Reuses glyphcalc/tests/test_abort_safety.py (burner font, per-expression classification) and
glyphcalc/tests/test_coretext.py (ctbatch) with the v2 oracle. The font is the one run_v2syntax.py
built for the same preset and boundary (rebuilt here if it is missing).
"""

import argparse
import json
import os
import random

import syntax_constants as names
from syntax_constants import constants
import misread_cases
import oracle_v2
import run_v2syntax
import rt1_cases
import testlib
import test_abort_safety
import test_coretext

ABORT_MIN_LENGTH = test_abort_safety.MINIMUM_LINE_LENGTH
OUTCOMES = (test_abort_safety.OUTCOME_CORRECT, test_abort_safety.OUTCOME_NO_RESULT,
            test_abort_safety.OUTCOME_PARTIAL, test_abort_safety.OUTCOME_WRONG)
GROWTH_LINES = ("1+1=", "-1+1=", "1.5+1=", "0.1+0.2=", "1+1+1+1=", "-1-1-1-1=", "1*2=", "7/3=")


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--preset", choices=sorted(run_v2syntax.PRESETS), default=run_v2syntax.PRESET_FULL)
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=constants.BOUNDARY_LOOSE)
        parser.add_argument("--sweep", type=int, default=300)
        parser.add_argument("--coretext-random", type=int, default=1500)
        parser.add_argument("--seed", type=int, default=7)
        parser.add_argument("--skip-abort", action="store_true")
        parser.add_argument("--skip-coretext", action="store_true")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def prepare(preset, boundary_mode):
    """Return (params, ttf path, display path, oracle) of the preset's prototype, building it if needed.

    Args:
        preset: run_v2syntax preset name.
        boundary_mode: loose or strict.
    """
    try:
        import build_v2syntax
        import inventory_v2syntax

        options = dict(run_v2syntax.PRESETS[preset])
        options["boundary_mode"] = boundary_mode
        params = inventory_v2syntax.SyntaxParams(**options)
        output_dir = os.path.join(names.SCRATCH_DIR, f"{preset}-{boundary_mode}")
        ttf_path = os.path.join(output_dir, build_v2syntax.PROTOTYPE_BASENAME + ".ttf")
        display_path = os.path.join(output_dir, build_v2syntax.PROTOTYPE_BASENAME + ".display.json")
        if not os.path.exists(ttf_path):
            built = build_v2syntax.build_font_v2(params, output_dir)
            ttf_path, display_path = built["ttf"], built["display"]
        oracle = oracle_v2.make_oracle(boundary_mode, params.integer_digits, params.fraction_digits,
                                       params.chain_operands, params.features())
        return params, ttf_path, display_path, oracle
    except Exception as error:
        raise RuntimeError(f"prepare({preset}, {boundary_mode}) failed: {error}") from error


def abort_lines(params, prefix):
    """Return representative v2 lines for the abort sweep (padded so the burners can exhaust the budget).

    Args:
        params: SyntaxParams.
        prefix: strict sentinel or nothing.
    """
    try:
        widest = "9" * params.integer_digits
        fraction = "9" * params.fraction_digits
        decimal = f"{widest}.{fraction}" if params.fraction_digits else widest
        bodies = ["1+1=", "3-5=", "-3+5=", "-3-5=", "12-4+7=", "1+2+3+4=", "0.5-0.5=", "1.5+2.25=",
                  "-0.5+0.25=", "1.5-2=", "12\u00d79=", "17/5=",
                  f"{widest}+1=", f"1-{widest}=", f"{decimal}+{decimal}=", f"-{decimal}-{decimal}-{decimal}-{decimal}=",
                  f"{widest}-1+{widest}-1="]
        lines = [prefix + body for body in bodies]
        lines.append(f"{prefix}1.5+2.25= {prefix}-3+5= {prefix}12\u00d79= {prefix}1+2+3+4= {prefix}3-5=")
        lines.append(f"{prefix}{decimal}+1= {prefix}-1-{widest}= {prefix}7/3=")
        return [line.ljust(ABORT_MIN_LENGTH) for line in lines]
    except Exception as error:
        raise RuntimeError(f"abort_lines failed: {error}") from error


def run_abort_sweep(params, ttf_path, display_path, oracle, sweep_count):
    """Run the forced-abort sweep; return a report dict.

    Args:
        params: SyntaxParams.
        ttf_path: prototype TTF.
        display_path: its display map.
        oracle: OracleV2.
        sweep_count: burner counts tested above the largest abort-free count, per line.
    """
    try:
        _widths, display_map = testlib.load_display_map(display_path)
        shaper = testlib.HarfBuzzShaper(ttf_path)
        burner_font = shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(test_abort_safety.build_burner_font(ttf_path)))
        prefix = " " if params.boundary_mode == constants.BOUNDARY_STRICT else ""
        totals = {outcome: 0 for outcome in OUTCOMES}
        clean_failures, lines = 0, []
        for text in abort_lines(params, prefix):
            summary = test_abort_safety.sweep_line(shaper, burner_font, display_map, oracle, text, sweep_count)
            lines.append(summary)
            for outcome, count in summary["outcomes_after_abort"].items():
                totals[outcome] += count
            if summary["clean_outcome"] != test_abort_safety.OUTCOME_CORRECT:
                clean_failures += 1
            print(f"[abort] {text.strip()[:50]:50s} aborted {summary['aborted_runs']:4d} "
                  f"{summary['outcomes_after_abort']} wrong-examples {summary['wrong_examples'][:1]}")
        if totals[test_abort_safety.OUTCOME_WRONG]:
            verdict = "unsafe"
        elif totals[test_abort_safety.OUTCOME_NO_RESULT] or totals[test_abort_safety.OUTCOME_PARTIAL]:
            verdict = "fail-closed"
        else:
            verdict = "abort-exact"
        return {"verdict": verdict, "outcomes_after_abort": totals, "aborted_runs_total": sum(totals.values()),
                "lines_wrong_without_abort": clean_failures, "lines": lines}
    except Exception as error:
        raise RuntimeError(f"run_abort_sweep failed: {error}") from error


def run_coretext(params, ttf_path, display_path, oracle, random_count, seed):
    """Shape lines with CoreText; compare with the oracle and with HarfBuzz; measure growth.

    Args:
        params: SyntaxParams.
        ttf_path: prototype TTF.
        display_path: its display map.
        oracle: OracleV2.
        random_count: random valid lines added to the fixed ones.
        seed: random seed.
    """
    try:
        _widths, display_map = testlib.load_display_map(display_path)
        shaper = testlib.HarfBuzzShaper(ttf_path)
        prefix = " " if params.boundary_mode == constants.BOUNDARY_STRICT else ""
        settings = {"integer_digits": params.integer_digits, "fraction_digits": params.fraction_digits,
                    "chain_operands": params.chain_operands, "negative_first": params.negative_first}
        lines = [case[0] for case in misread_cases.MISREAD_CASES]
        lines += [case[0] for case in rt1_cases.RT1_CASES] + rt1_cases.strict_split_lines()
        lines += [prefix + text for text in GROWTH_LINES]
        lines += run_v2syntax.random_valid_lines(random.Random(seed), settings, random_count)
        lines = [line for line in lines if "\n" not in line and line.strip()]
        results = test_coretext.shape_with_coretext(ttf_path, lines)
        oracle_failures, harfbuzz_differences = [], []
        for text, (glyph_names, clusters) in zip(lines, results):
            decoded = testlib.decode_glyphs(glyph_names, clusters, text, display_map)
            expected = oracle.render(text)
            if decoded != expected and len(oracle_failures) < 10:
                oracle_failures.append({"input": text, "coretext": decoded, "oracle": expected})
            elif decoded != expected:
                oracle_failures.append(None)
            harfbuzz_names, _clusters, _ok = shaper.shape_full(text)
            if harfbuzz_names != glyph_names:
                harfbuzz_differences.append(text)
        growth = {}
        for text, (glyph_names, _clusters) in zip(lines, results):
            if text.strip() in GROWTH_LINES and text.startswith(prefix):
                growth[text.strip()] = round(len(glyph_names) / len(text), 2)
        return {"lines": len(lines), "oracle_failures": len(oracle_failures),
                "oracle_failure_examples": [item for item in oracle_failures if item][:10],
                "harfbuzz_name_differences": len(harfbuzz_differences),
                "harfbuzz_difference_examples": harfbuzz_differences[:10],
                "coretext_growth": growth, "coretext_max_growth": max(growth.values()) if growth else None}
    except Exception as error:
        raise RuntimeError(f"run_coretext failed: {error}") from error


def main(argv=None):
    """Command-line entry point; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        params, ttf_path, display_path, oracle = prepare(arguments.preset, arguments.boundary)
        report = {"preset": arguments.preset, "boundary": arguments.boundary, "font": ttf_path}
        failed = False
        if not arguments.skip_abort:
            report["abort"] = run_abort_sweep(params, ttf_path, display_path, oracle, arguments.sweep)
            print("ABORT", report["abort"]["verdict"], report["abort"]["outcomes_after_abort"],
                  "clean failures", report["abort"]["lines_wrong_without_abort"])
            failed |= report["abort"]["verdict"] == "unsafe" or report["abort"]["lines_wrong_without_abort"] > 0
        if not arguments.skip_coretext:
            report["coretext"] = run_coretext(params, ttf_path, display_path, oracle, arguments.coretext_random,
                                              arguments.seed)
            print("CORETEXT", {key: value for key, value in report["coretext"].items() if not key.endswith("examples")})
            for example in report["coretext"]["oracle_failure_examples"][:5]:
                print("   ", example)
            failed |= report["coretext"]["oracle_failures"] > 0
        os.makedirs(names.REPORTS_DIR, exist_ok=True)
        report_path = os.path.join(names.REPORTS_DIR, f"verify-{arguments.preset}-{arguments.boundary}.json")
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print("report", report_path)
        return 1 if failed else 0
    except Exception as error:
        raise RuntimeError(f"verify main failed: {error}") from error


if __name__ == "__main__":
    raise SystemExit(main())
