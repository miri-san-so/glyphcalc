#!/usr/bin/env python3
"""RT10: every `A/B=` with A in 0..999 and B typed with a leading zero (`00`..`09`, `000`..`099`), v3.3-speed vs v3.2.

The builder's exhaustive A/B sweep never types a leading zero, so the K = 2 path with a typed 2-digit divisor below
10 (and `00`) is reached only by its corpus. Here each line is compared two ways, plain and ss02:
    visible   the visible signature (visible_rt10.Shaper.signature) must equal v3.2's;
    hidden    the full (glyph, cluster, advance) stream, mapped as in v3.3-speed/compare_final.py (kd2Op -> kdOp,
              CASCADE cells by family and digit, any other kd2 glyph a difference); differences are counted only.

Usage: python3 research/artifacts/rt10/leading_zero_sweep.py --reference-dir V32_FONTS_DIR --style Regular --report OUT
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "v3.3-speed"))

import compare_final  # noqa: E402
import visible_rt10  # noqa: E402
from testlib import constants  # noqa: E402

DIVISORS = tuple(f"0{digit}" for digit in range(10)) + tuple(f"0{value:02d}" for value in range(100))
FEATURES = {"plain": {}, "ss02": {"ss02": True}}
MAX_LISTED = 30


def candidate_key(name):
    """Return the comparison key of a candidate glyph name, as compare_final.id_map maps it.

    Args:
        name: internal glyph name of the candidate.
    """
    try:
        if name.startswith(compare_final.SMALL_OPERATOR_PREFIX):
            return compare_final.OPERATOR_PREFIX + name[len(compare_final.SMALL_OPERATOR_PREFIX):]
        if name.startswith(compare_final.SMALL_PREFIX):
            return str(compare_final.NO_GLYPH)
        return compare_final.canonical(name)
    except Exception as error:
        raise RuntimeError(f"candidate_key({name}) failed: {error}") from error


def main(argv=None):
    """Run the sweep for one style and write the report; return 1 on any visible difference.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--reference-dir", required=True)
        parser.add_argument("--style", default="Regular")
        parser.add_argument("--report", required=True)
        arguments = parser.parse_args(argv)
        candidate_path = constants.font_paths(arguments.style)["ttf"]
        reference_path = os.path.join(arguments.reference_dir, f"GlyphCalc-{arguments.style}.ttf")
        candidate = visible_rt10.Shaper(candidate_path)
        reference = visible_rt10.Shaper(reference_path)
        candidate_keys = [candidate_key(name) for name in candidate.id_names]
        reference_keys = [compare_final.canonical(name) for name in reference.id_names]
        prefix = "=" if arguments.style == "Strict" else ""
        totals = {"lines": 0, "visible_differences": 0, "hidden_differences": 0}
        visible_list, hidden_by_divisor = [], {}
        for left in range(1000):
            for divisor in DIVISORS:
                text = f"{prefix}{left}/{divisor}="
                for feature_name, features in FEATURES.items():
                    totals["lines"] += 1
                    cand_ids, cand_clusters, cand_advances = candidate.shape(text, features)
                    ref_ids, ref_clusters, ref_advances = reference.shape(text, features)
                    cand_stream = [(candidate_keys[glyph], cluster, advance) for glyph, cluster, advance
                                   in zip(cand_ids, cand_clusters, cand_advances)]
                    ref_stream = [(reference_keys[glyph], cluster, advance) for glyph, cluster, advance
                                  in zip(ref_ids, ref_clusters, ref_advances)]
                    if cand_stream == ref_stream:
                        continue
                    totals["hidden_differences"] += 1
                    hidden_by_divisor[divisor] = hidden_by_divisor.get(divisor, 0) + 1
                    if candidate.signature(text, features)[0] != reference.signature(text, features)[0]:
                        totals["visible_differences"] += 1
                        if len(visible_list) < MAX_LISTED:
                            visible_list.append({"text": text, "features": feature_name})
        print(f"[{arguments.style}] {totals}; hidden differences by divisor: {hidden_by_divisor}")
        for item in visible_list:
            print(f"    VISIBLE {item}")
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump({"totals": totals, "hidden_by_divisor": hidden_by_divisor, "visible": visible_list}, handle,
                      indent=1)
        return 1 if totals["visible_differences"] else 0
    except Exception as error:
        raise RuntimeError(f"leading_zero_sweep main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
