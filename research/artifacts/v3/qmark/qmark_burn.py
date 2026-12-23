#!/usr/bin/env python3
"""Forced nested-call exhaustion on HarfBuzz 2.x: K always-on burner passes registered under rlig.

Usage: python3 qmark_burn.py [--style Regular] [--versions 2.6.4,3.4.0] [--max-burners 120] [--step 1]

HarfBuzz 2.6.4 charges nested calls only and, when max_ops = max(64 x length, 1024) runs out,
silently refuses further nested calls (D38). The shipping font stays far below that limit on every
legal line (packed lines are all correct), so this script moves the limit instead: it writes copies
of the font with K identity-calling burner lookups at the FRONT of rlig (each costs one nested call
per glyph), shapes a set of lines with the real hbshape driver, and classifies every output
(`=?` stripped) as CORRECT / NO RESULT / PARTIAL / WRONG, counting `=?` versus bare '=' per expression.
"""

import argparse
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_abort_safety as abort  # noqa: E402
import test_hb_versions as hbv  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402

from fontTools.ttLib import TTFont  # noqa: E402

hbv.hb_constants.BIN_DIR = os.path.dirname(qc.HB_BIN_TEMPLATE.format(version="x"))
RLIG_TAG = "rlig"
BURN_BODIES = ("1+1=", "129+871=", "3-5=", "12\u00d79=", "17/5=", "7\u00f70=", "99+99= 5-7= 3\u00d74=", "1+1= " * 5)


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default="Regular")
        parser.add_argument("--versions", default="2.6.4,3.4.0")
        parser.add_argument("--max-burners", type=int, default=120)
        parser.add_argument("--step", type=int, default=1)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def burn_font_bytes(font_path, count):
    """Return a copy of the font with ``count`` always-on burner passes at the front of rlig.

    Args:
        font_path: TTF path.
        count: number of burner lookups.
    """
    try:
        font = TTFont(font_path)
        gsub = font["GSUB"].table
        old_lookups = list(gsub.LookupList.Lookup)
        shift = 1 + count
        for lookup in old_lookups:
            for lookup_type, subtable in abort.inner_subtables(lookup):
                for record in abort.substitution_records(lookup_type, subtable):
                    record.LookupListIndex += shift
        glyph_order = font.getGlyphOrder()
        burner = abort.make_burner_lookup(glyph_order, 0)
        gsub.LookupList.Lookup = [abort.make_identity_lookup(glyph_order)] + [burner] * count + old_lookups
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        seen = set()
        for feature_record in gsub.FeatureList.FeatureRecord:
            feature = feature_record.Feature
            if id(feature) in seen:
                continue
            seen.add(id(feature))
            shifted = [index + shift for index in feature.LookupListIndex]
            feature.LookupListIndex = (list(range(1, 1 + count)) + shifted) if feature_record.FeatureTag == RLIG_TAG else shifted
            feature.LookupCount = len(feature.LookupListIndex)
        output = io.BytesIO()
        font.save(output)
        return output.getvalue()
    except Exception as error:
        raise RuntimeError(f"burn_font_bytes({count}) failed: {error}") from error


def main(argv=None):
    """Sweep K and write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        base = os.path.join(qc.QMARK_DIR, qc.FONT_NAME_TEMPLATE.format(style=arguments.style))
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        widths, display_map = qmark_common.load_sentinel_display(base + ".display.json")
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        lines = [(prefix + body).ljust(abort.MINIMUM_LINE_LENGTH) for body in BURN_BODIES]
        os.makedirs(qc.SCRATCH_DIR, exist_ok=True)
        report = {"style": arguments.style, "lines": lines, "versions": {}}
        for version in arguments.versions.split(","):
            totals = {qc.OUTCOME_CORRECT: 0, qc.OUTCOME_NO_RESULT: 0, qc.OUTCOME_PARTIAL: 0, qc.OUTCOME_WRONG: 0}
            states, rows, wrong = {}, [], []
            bare_untouched = 0
            for count in range(0, arguments.max_burners + 1, arguments.step):
                font_path = os.path.join(qc.SCRATCH_DIR, f"burn-{version}-{arguments.style}.ttf")
                with open(font_path, "wb") as font_file:
                    font_file.write(burn_font_bytes(base + ".ttf", count))
                _, shaped, _ = hbv.run_driver(version, font_path, lines, qc.SCRATCH_DIR)
                row = {"burners": count}
                for text, (_ok, names, clusters) in zip(lines, shaped):
                    info = qmark_common.analyse(names, clusters, text, display_map, oracle, widths)
                    outcome = qmark_common.classify_stripped(info["stripped"], text, oracle)
                    totals[outcome] += 1
                    row.setdefault(outcome, 0)
                    row[outcome] += 1
                    if outcome == qc.OUTCOME_WRONG and len(wrong) < 5:
                        wrong.append({"burners": count, "input": text, "shown": info["stripped"][:120]})
                    for expression in info["expressions"]:
                        states[expression["state"]] = states.get(expression["state"], 0) + 1
                        row[expression["state"]] = row.get(expression["state"], 0) + 1
                        if expression["state"] == qc.EQ_STATE_BARE and not info["touched"]:
                            bare_untouched += 1
                rows.append(row)
            report["versions"][version] = {"outcome_totals": totals, "expression_states": states,
                                           "bare_equal_with_no_pipeline_glyph": bare_untouched,
                                           "wrong_examples": wrong, "rows": rows}
            print(f"[burn hb {version}] {totals} states {states} untouched-bare {bare_untouched}", flush=True)
        path = arguments.report or os.path.join(qc.RESULTS_DIR, f"burn-{arguments.style}.json")
        qmark_common.write_json(path, report)
        wrong_total = sum(entry["outcome_totals"][qc.OUTCOME_WRONG] for entry in report["versions"].values())
        return 0 if wrong_total == 0 else 1
    except Exception as error:
        raise RuntimeError(f"qmark_burn main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
