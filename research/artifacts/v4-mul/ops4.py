"""Op share of x lines, v3.4 vs v4-mul, on the real engines (rt4probe-*, unlimited budget) (scratch, MEASURED).

Corpus: every length pair 1..20 x 1..20 (nines and one random line), packed lines and D65's worst line.
Usage: python3 ops4.py OUT_JSON
"""
import json
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/tests")

import test_abort_engines as engines  # noqa: E402

V34 = "/private/tmp/claude-501/s/017868631822/scratchpad/v4/check/old34/GlyphCalc-Regular.ttf"
V4 = "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/fonts/GlyphCalc-Regular.ttf"
BUDGET_FORMULA = {"2.6.4": (64, 1024), "3.4.0": (1024, 16384), "8.0.0": (1024, 16384), "11.0.0": (1024, 16384),
                  "14.2.1": (4096, 65536), "15.2.0": (65536, 524288)}
TIMES, EQ, SEP = "\u00d7", "=", " "


def budget(version, length):
    """Return max_ops of an engine version for an input of length characters."""
    try:
        factor, floor = BUDGET_FORMULA[version]
        return max(factor * length, floor)
    except Exception as error:
        raise RuntimeError(f"budget failed: {error}") from error


def corpus():
    """Return [(label, line)]."""
    try:
        rng = random.Random(7)
        lines = []
        for a_len in range(1, 21):
            for b_len in range(1, 21):
                lines.append((f"{a_len}x{b_len} nines", f"{'9' * a_len}{TIMES}{'9' * b_len}{EQ}"))
                lines.append((f"{a_len}x{b_len} random", f"{rng.randrange(10 ** (a_len - 1), 10 ** a_len)}{TIMES}"
                                                         f"{rng.randrange(10 ** (b_len - 1), 10 ** b_len)}{EQ}"))
        packs = [("packed 9x9 x 6", [("9", "9")] * 6), ("packed 9x9 x 20", [("9", "9")] * 20),
                 ("packed 1x20 x 3", [("1", "9" * 20)] * 3), ("packed 20x20 x 3", [("9" * 20, "9" * 20)] * 3),
                 ("packed 2/4/6/8 nines", [("9" * size, "9" * size) for size in (2, 4, 6, 8)])]
        for label, items in packs:
            lines.append((label, SEP.join(f"{left}{TIMES}{right}{EQ}" for left, right in items)))
        lines.append(("D65 worst 999x99999999999", f"999{TIMES}99999999999{EQ}"))
        return lines
    except Exception as error:
        raise RuntimeError(f"corpus failed: {error}") from error


def main():
    """Measure and print op shares."""
    try:
        lines = corpus()
        results = {}
        for version in sys.argv[2:] or engines.VERSIONS:
            probe = engines.find_probe(version)
            rows = []
            runs = {name: engines.run_probe(probe, path, [(text, engines.UNLIMITED) for _label, text in lines])
                    for name, path in (("v34", V34), ("v4", V4))}
            for index, (label, text) in enumerate(lines):
                limit = budget(version, len(text))
                rows.append({"label": label, "len": len(text), "budget": limit,
                             "v34_ops": runs["v34"][index][1], "v4_ops": runs["v4"][index][1],
                             "v34_share": 100.0 * runs["v34"][index][1] / limit,
                             "v4_share": 100.0 * runs["v4"][index][1] / limit})
            results[version] = rows
            worst_v4 = max(rows, key=lambda row: row["v4_share"])
            worst_v34 = max(rows, key=lambda row: row["v34_share"])
            pick = {row["label"]: row for row in rows}
            print(f"MEASURED {version:7} v4 worst {worst_v4['v4_share']:6.2f}% [{worst_v4['label']}]  v3.4 worst "
                  f"{worst_v34['v34_share']:6.2f}% [{worst_v34['label']}]  20x20 nines v3.4 "
                  f"{pick['20x20 nines']['v34_share']:.2f}% v4 {pick['20x20 nines']['v4_share']:.2f}%  D65 line v3.4 "
                  f"{pick['D65 worst 999x99999999999']['v34_share']:.2f}% v4 "
                  f"{pick['D65 worst 999x99999999999']['v4_share']:.2f}%", flush=True)
        with open(sys.argv[1], "w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=1)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
