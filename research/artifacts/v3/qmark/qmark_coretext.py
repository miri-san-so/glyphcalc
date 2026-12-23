#!/usr/bin/env python3
"""CoreText run of the `=?` font: ~200 lines vs the oracle and vs HarfBuzz, and the growth-cap font.

Usage:
    python3 qmark_coretext.py --style Regular                 # 200+ lines, compare with HarfBuzz
    python3 qmark_coretext.py --style Regular --cap-font F --cap-display D   # a font whose `1+1=`
        exceeds 128 x its input length (built with build_qmark_font.py --addsub-digits 520)

CoreText skips every later lookup once the glyph count exceeds about 128 x the input length (D29).
"""

import argparse
import os
import subprocess
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

SWIFT_SOURCE = os.path.join(qc.TESTS_DIR, "coretext", "ctbatch.swift")
SWIFT_BINARY = os.path.join(qc.BUILD_DIR, "ctbatch")
CAP_LINES = ("1+1=", "9-9=", "1+1=2+2=", " 1+1=", " 12+34=", " 1+1= 2+2=", " 9-9=", " 5\u00d73=", " 7/2=", " 1+1=  1+1=")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default="Regular")
        parser.add_argument("--cap-font", default=None)
        parser.add_argument("--cap-display", default=None)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def ensure_binary():
    """Compile ctbatch.swift into the build directory if needed."""
    try:
        if os.path.exists(SWIFT_BINARY) and os.path.getmtime(SWIFT_BINARY) >= os.path.getmtime(SWIFT_SOURCE):
            return SWIFT_BINARY
        os.makedirs(qc.BUILD_DIR, exist_ok=True)
        subprocess.run([constants.SWIFT_COMPILER, "-O", SWIFT_SOURCE, "-o", SWIFT_BINARY], check=True)
        return SWIFT_BINARY
    except Exception as error:
        raise RuntimeError(f"ensure_binary failed: {error}") from error


def shape_with_coretext(font_path, lines):
    """Shape all lines in one ctbatch process; return (names, clusters) per line.

    Args:
        font_path: TTF path.
        lines: input lines.
    """
    try:
        os.makedirs(qc.SCRATCH_DIR, exist_ok=True)
        text_path = os.path.join(qc.SCRATCH_DIR, "ct_cases.txt")
        with open(text_path, "w", encoding="utf-8") as text_file:
            text_file.write("\n".join(lines) + "\n")
        completed = subprocess.run([ensure_binary(), font_path, text_path], capture_output=True, text=True, check=True)
        results = []
        for output_line in completed.stdout.strip("\n").split("\n"):
            names, clusters = [], []
            for item in output_line.strip()[1:-1].split("|"):
                glyph_name, _, cluster_text = item.rpartition("=")
                names.append(glyph_name)
                clusters.append(int(cluster_text))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"ctbatch returned {len(results)} lines for {len(lines)} inputs")
        return results
    except Exception as error:
        raise RuntimeError(f"shape_with_coretext failed: {error}") from error


def main(argv=None):
    """Run the CoreText comparison.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        base = os.path.join(qc.QMARK_DIR, qc.FONT_NAME_TEMPLATE.format(style=arguments.style))
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        report = {"style": arguments.style}
        if arguments.cap_font:
            widths, display_map = qmark_common.load_sentinel_display(arguments.cap_display)
            oracle = testlib.build_oracle_pattern(widths, boundary_mode, decomposes=False)
            lines = list(CAP_LINES)
            shaped = shape_with_coretext(arguments.cap_font, lines)
            rows = []
            for text, (names, clusters) in zip(lines, shaped):
                info = qmark_common.analyse(names, clusters, text, display_map, oracle, widths)
                rows.append({"input": text, "glyphs": len(names), "ratio": round(len(names) / len(text), 1),
                             "stripped": info["stripped"], "oracle": oracle.render(text),
                             "qmarks": len(info["qmarks"]), "states": [e["state"] for e in info["expressions"]],
                             "outcome": qmark_common.classify_stripped(info["stripped"], text, oracle),
                             "tail_glyphs": names[:6] + ["..."] + names[-3:]})
                print(rows[-1], flush=True)
            report["cap_font"] = {"font": arguments.cap_font, "rows": rows}
            path = arguments.report or os.path.join(qc.RESULTS_DIR, f"coretext-capfont-{arguments.style}.json")
            qmark_common.write_json(path, report)
            return 0 if all(row["outcome"] != qc.OUTCOME_WRONG for row in rows) else 1
        widths, display_map = qmark_common.load_sentinel_display(base + ".display.json")
        oracle_ct = testlib.build_oracle_pattern(widths, boundary_mode, decomposes=False)
        oracle_hb = testlib.build_oracle_pattern(widths, boundary_mode)
        lines = [text for text in __import__("qmark_versions").select_lines(widths, boundary_mode)
                 if "\t" not in text]
        lines += [(" " if boundary_mode == constants.BOUNDARY_LOOSE else " ") + body for body in
                  ("1+1=", "1-2=", "1\u00d72=", "9/3=", "1/0=", "0+0=", "99999999999999999999\u00d799999999999999999999=")]
        coretext = shape_with_coretext(base + ".ttf", lines)
        shaper = testlib.HarfBuzzShaper(base + ".ttf")
        mismatch, same_glyphs, qmarks = [], 0, {}
        for text, (names, clusters) in zip(lines, coretext):
            info = qmark_common.analyse(names, clusters, text, display_map, oracle_ct, widths)
            hb_names, hb_clusters, _ok = shaper.shape_full(text)
            if info["stripped"] != oracle_ct.render(text):
                mismatch.append({"input": text[:60], "expected": oracle_ct.render(text)[:60], "actual": info["stripped"][:60]})
            if [n for n in names] == hb_names:
                same_glyphs += 1
            for qmark in info["qmarks"]:
                qmarks[qmark["reason"]] = qmarks.get(qmark["reason"], 0) + 1
        report.update({"lines": len(lines), "mismatch_vs_oracle": len(mismatch), "examples": mismatch[:5],
                       "glyph_sequence_equal_to_harfbuzz": same_glyphs, "qmark_by_reason": qmarks})
        print({key: report[key] for key in ("lines", "mismatch_vs_oracle", "glyph_sequence_equal_to_harfbuzz", "qmark_by_reason")})
        path = arguments.report or os.path.join(qc.RESULTS_DIR, f"coretext-{arguments.style}.json")
        qmark_common.write_json(path, report)
        return 0 if not mismatch else 1
    except Exception as error:
        raise RuntimeError(f"qmark_coretext main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
