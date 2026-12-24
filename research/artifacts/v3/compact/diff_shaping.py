#!/usr/bin/env python3
"""Differential shaping check for GSUB compaction (research/v3-compact.md, part A).

Usage:
    python3 research/artifacts/v3/compact/diff_shaping.py --base BASE.ttf --test TEST.ttf --style Regular|Strict
                                                          [--jobs 3] [--report PATH] [--no-exhaustive]

Shapes every line of tests/test_harfbuzz.py's suites (exhaustive included, the seed of the shipped run) with
both fonts in uharfbuzz (HarfBuzz 15), three times: default features, ss01 and ss02. A line passes when both
shapings give the same glyph IDs, clusters, advances, offsets and success flag. The glyph flags (unsafe to
break / concat) are compared too and counted apart: they never change what is drawn.

The two fonts must have the same glyph order (compaction only rewrites GSUB), which is checked first.
Exit status 1 on any difference in glyphs, clusters, positions or success.
"""

import argparse
import concurrent.futures
import json
import os
import sys
import time
import types

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR))))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

FEATURE_SETS = (("default", {}), ("ss01", {"ss01": True}), ("ss02", {"ss02": True}))
CHUNK_LINES = 2000
EXAMPLES_KEPT = 10
STYLE_BOUNDARY = {constants.STYLE_REGULAR: constants.BOUNDARY_LOOSE, constants.STYLE_STRICT: constants.BOUNDARY_STRICT}
WORKER_STATE = {}


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--base", required=True)
        parser.add_argument("--test", required=True)
        parser.add_argument("--style", choices=list(STYLE_BOUNDARY), default=constants.STYLE_REGULAR)
        parser.add_argument("--jobs", type=int, default=3)
        parser.add_argument("--no-exhaustive", action="store_true")
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def load_font(path):
    """Return a uharfbuzz Font for a TTF path.

    Args:
        path: TTF path.
    """
    try:
        import uharfbuzz
        with open(path, "rb") as font_file:
            face = uharfbuzz.Face(font_file.read())
        return uharfbuzz.Font(face)
    except Exception as error:
        raise RuntimeError(f"load_font({path}) failed: {error}") from error


def shape_record(font, text, features):
    """Return (success, glyph tuple, flag tuple) of one shaping with hb_shape_full.

    Args:
        font: uharfbuzz Font.
        text: the line.
        features: feature dict.
    """
    try:
        import uharfbuzz
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        succeeded = True
        try:
            uharfbuzz.shape(font, buffer, features, shapers=["ot"])
        except Exception:
            succeeded = False
        glyphs = tuple((info.codepoint, info.cluster, position.x_advance, position.x_offset, position.y_offset)
                       for info, position in zip(buffer.glyph_infos, buffer.glyph_positions))
        flags = tuple(info.flags for info in buffer.glyph_infos)
        return succeeded, glyphs, flags
    except Exception as error:
        raise RuntimeError(f"shape_record failed: {error}") from error


def init_worker(base_path, test_path):
    """Load both fonts once per worker process.

    Args:
        base_path: reference TTF.
        test_path: compacted TTF.
    """
    try:
        WORKER_STATE["base"] = load_font(base_path)
        WORKER_STATE["test"] = load_font(test_path)
    except Exception as error:
        raise RuntimeError(f"init_worker failed: {error}") from error


def compare_chunk(lines):
    """Compare one chunk of lines under every feature set; return a summary dict.

    Args:
        lines: list of input lines.
    """
    try:
        summary = {"shapings": 0, "glyph_differences": 0, "flag_differences": 0, "aborts": 0, "examples": []}
        for text in lines:
            for label, features in FEATURE_SETS:
                base_ok, base_glyphs, base_flags = shape_record(WORKER_STATE["base"], text, features)
                test_ok, test_glyphs, test_flags = shape_record(WORKER_STATE["test"], text, features)
                summary["shapings"] += 1
                summary["aborts"] += int(not base_ok) + int(not test_ok)
                if base_ok != test_ok or base_glyphs != test_glyphs:
                    summary["glyph_differences"] += 1
                    if len(summary["examples"]) < EXAMPLES_KEPT:
                        summary["examples"].append({"features": label, "text": text[:120]})
                elif base_flags != test_flags:
                    summary["flag_differences"] += 1
        return summary
    except Exception as error:
        raise RuntimeError(f"compare_chunk failed: {error}") from error


def collect_lines(style, exhaustive):
    """Return every line of test_harfbuzz's suites for a style (the shipped seed and counts).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        exhaustive: add the exhaustive suites.
    """
    try:
        boundary_mode = STYLE_BOUNDARY[style]
        arguments = types.SimpleNamespace(seed=20261223, cases_per_operator=3000, exhaustive=exhaustive, sample_every=1)
        suites = test_harfbuzz.build_suites(arguments, constants.DEFAULT_MAX_DIGITS, boundary_mode)
        return [text for _name, suite_lines, _expected in suites for text in suite_lines]
    except Exception as error:
        raise RuntimeError(f"collect_lines failed: {error}") from error


def main(argv=None):
    """Run the comparison and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        from fontTools.ttLib import TTFont
        if TTFont(arguments.base).getGlyphOrder() != TTFont(arguments.test).getGlyphOrder():
            raise RuntimeError("the two fonts have different glyph orders")
        started = time.perf_counter()
        lines = collect_lines(arguments.style, not arguments.no_exhaustive)
        chunks = [lines[index:index + CHUNK_LINES] for index in range(0, len(lines), CHUNK_LINES)]
        total = {"lines": len(lines), "shapings": 0, "glyph_differences": 0, "flag_differences": 0, "aborts": 0,
                 "examples": []}
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs, initializer=init_worker,
                                                    initargs=(arguments.base, arguments.test)) as pool:
            for part in pool.map(compare_chunk, chunks):
                for key in ("shapings", "glyph_differences", "flag_differences", "aborts"):
                    total[key] += part[key]
                total["examples"] += part["examples"][:EXAMPLES_KEPT - len(total["examples"])]
        total.update({"base": arguments.base, "test": arguments.test, "style": arguments.style,
                      "seconds": round(time.perf_counter() - started, 1)})
        print(json.dumps(total, indent=1, ensure_ascii=False))
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(total, report_file, indent=1, ensure_ascii=False)
        return 0 if total["glyph_differences"] == 0 else 1
    except Exception as error:
        raise RuntimeError(f"diff_shaping main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
