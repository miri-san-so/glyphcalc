#!/usr/bin/env python3
"""CoreText check of the tiered + / - rods: correctness vs the oracle and glyph streams vs HarfBuzz.

Usage:
    swiftc -O glyphcalc/tests/coretext/ctbatch.swift -o research/artifacts/v3/tiers/build/ctbatch
    python3 research/artifacts/v3/tiers/coretext_tiers.py [--fonts 20] [--seed S] [--report PATH]

Lines (about 300 per font): short sums / differences (1..W1 digits), the W1 / W1+1 boundary, 21-digit
operands, 169-digit operands, the 170-digit overflow, multi-expression lines and a few x / / lines.
Only characters the font covers are used, so CoreText (which does not decompose) shapes one run.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tiers_constants  # noqa: E402
import constants  # noqa: E402
import testlib  # noqa: E402
import test_tiers  # noqa: E402

DEFAULT_FONTS = "20"
DEFAULT_SEED = 404
REPORT_PATH = os.path.join(tiers_constants.RESULTS_DIR, "coretext_tiers.json")
SHORT_COUNT = 130
LONG_COUNT = 60
MULTI_COUNT = 80
MAX_SHOWN = 4
OUTPUT_OPEN = "["
OUTPUT_CLOSE = "]"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--fonts", default=DEFAULT_FONTS)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def shape_coretext(font_path, lines):
    """Return (names, clusters) per line shaped by CoreText (ctbatch).

    Args:
        font_path: TTF path.
        lines: input texts.
    """
    try:
        os.makedirs(tiers_constants.SCRATCH_DIR, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8",
                                         dir=tiers_constants.SCRATCH_DIR) as lines_file:
            lines_file.write("\n".join(lines) + "\n")
            lines_path = lines_file.name
        completed = subprocess.run([tiers_constants.CORETEXT_BINARY, font_path, lines_path], capture_output=True,
                                   text=True, check=True)
        os.unlink(lines_path)
        results = []
        for output_line in completed.stdout.splitlines():
            body = output_line.strip()
            if body.startswith(OUTPUT_OPEN) and body.endswith(OUTPUT_CLOSE):
                body = body[1:-1]
            names, clusters = [], []
            for item in body.split(tiers_constants.GLYPH_SEPARATOR) if body else []:
                name, cluster = item.rsplit(tiers_constants.CLUSTER_SEPARATOR, 1)
                names.append(name)
                clusters.append(int(cluster))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"{len(results)} CoreText outputs for {len(lines)} lines")
        return results
    except Exception as error:
        raise RuntimeError(f"shape_coretext failed: {error}") from error


def coretext_lines(tier1_digits, seed):
    """Return the line set of one font.

    Args:
        tier1_digits: W1.
        seed: random seed.
    """
    try:
        random_source = testlib.make_random_source(seed + tier1_digits)
        lines = []
        for _ in range(SHORT_COUNT):
            lines.append(test_tiers.random_addsub(random_source, tier1_digits, False))
        for length in (tier1_digits - 1, tier1_digits, tier1_digits + 1, tier1_digits + 2, 21):
            lines += ["9" * length + "+1=", "1-" + "9" * length + "=", "1" + "0" * (length - 1) + "-1=",
                      test_tiers.digits_text(random_source, length) + "+" + test_tiers.digits_text(random_source, length) + "="]
        for _ in range(LONG_COUNT // 2):
            left = test_tiers.digits_text(random_source, 21)
            right = test_tiers.digits_text(random_source, random_source.randint(1, 21))
            operator_char = random_source.choice((tiers_constants.CHAR_PLUS, tiers_constants.CHAR_MINUS))
            lines.append(f"{left}{operator_char}{right}=" if random_source.random() < 0.5 else f"{right}{operator_char}{left}=")
        for _ in range(LONG_COUNT // 2):
            left = test_tiers.digits_text(random_source, 169)
            right = test_tiers.digits_text(random_source, random_source.randint(1, 169))
            operator_char = random_source.choice((tiers_constants.CHAR_PLUS, tiers_constants.CHAR_MINUS))
            lines.append(f"{left}{operator_char}{right}=" if random_source.random() < 0.5 else f"{right}{operator_char}{left}=")
        lines += ["9" * 169 + "+" + "9" * 169 + "=", "1-" + "9" * 169 + "=", "9" * 170 + "+1=", "1+" + "9" * 170 + "="]
        lines += test_tiers.multi_lines(random_source, tier1_digits, MULTI_COUNT, "")
        lines += ["12\u00d79=", "512*512=", "17/5=", "7\u00f70=", "1+1= 2+2= 3-5="]
        return lines
    except Exception as error:
        raise RuntimeError(f"coretext_lines({tier1_digits}) failed: {error}") from error


def check_font(label, seed):
    """Run the CoreText comparison for one font; return its summary.

    Args:
        label: font label (test_tiers.font_entry).
        seed: random seed.
    """
    try:
        font_path, display_path, _style = test_tiers.font_entry(label)
        widths, display_map = testlib.load_display_map(display_path)
        oracle = testlib.build_oracle_pattern(widths, constants.BOUNDARY_LOOSE, decomposes=False)
        tier1_digits = test_tiers.tier1_of(display_path) or tiers_constants.DEFAULT_TIER1_DIGITS
        lines = coretext_lines(tier1_digits, seed)
        coretext = shape_coretext(font_path, lines)
        shaper = testlib.HarfBuzzShaper(font_path)
        wrong, stream_differences, growth = [], [], []
        for text, (names, clusters) in zip(lines, coretext):
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            if actual != expected:
                wrong.append({"input": text[:100], "expected": expected[:140], "actual": actual[:140]})
            harfbuzz_names, _clusters, _succeeded = shaper.shape_full(text)
            if harfbuzz_names != names:
                stream_differences.append(text[:100])
            growth.append(len(names) / len(text))
        summary = {"font": os.path.relpath(font_path, tiers_constants.PROTOTYPE_DIR), "cases": len(lines),
                   "correct": len(lines) - len(wrong), "glyph_streams_identical": len(lines) - len(stream_differences),
                   "max_growth": round(max(growth), 2), "wrong_examples": wrong[:MAX_SHOWN],
                   "stream_difference_examples": stream_differences[:MAX_SHOWN]}
        print(f"[{label}] CoreText {summary['correct']}/{len(lines)} correct, glyph streams identical to HarfBuzz on "
              f"{summary['glyph_streams_identical']}/{len(lines)}, max growth {summary['max_growth']}x")
        for item in wrong[:MAX_SHOWN]:
            print(f"   {item['input'][:80]!r}\n     expected {item['expected'][:100]!r}\n     actual   {item['actual'][:100]!r}")
        return summary
    except Exception as error:
        raise RuntimeError(f"check_font({label}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        if not os.path.exists(tiers_constants.CORETEXT_BINARY):
            raise RuntimeError(f"missing {tiers_constants.CORETEXT_BINARY}; compile ctbatch.swift first")
        report = {label: check_font(label, arguments.seed) for label in arguments.fonts.split(",")}
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return 0 if all(entry["correct"] == entry["cases"] for entry in report.values()) else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
