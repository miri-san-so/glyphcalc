#!/usr/bin/env python3
"""Check the independent outline decoder against the oracle and the display-map decoder.

Usage:
    python3 tests/test_outline_decoder.py [--cases-per-operator K] [--seed S]

For the Regular and Strict fonts: shape the test_harfbuzz suites (about K cases per operator plus
the rt1 and edge suites, no exhaustive suite) with uharfbuzz and require
    outline decode == oracle rendering == display-map decode.
Then each font is subset with pyftsubset (default options, --unicodes='*') and, if it works, with
hb-subset; glyph names and glyph IDs may change, which is why the decoder is outline based. The
canary cases plus 200 random lines are shaped on every subset font, decoded with an OutlineDecoder
built from the SUBSET font and compared with the oracle. Finally glyph_distinctness.py checks from
the outlines that no letter is drawn like a digit (RT4-A5) and that every barred (repeating) result
digit differs from every plain result digit by its bar (D55).

D55 (v2.1): every division line of the suites is also shaped with ss02 on (the remainder form) and
must give outline decode == remainder-form oracle == display-map decode; and every result and pending
glyph of the font, each decoded alone from its outline (the barred digits and the division points
included), must equal its display-map text.

Writes tests/reports/outline-decoder.json and exits 1 on any failure.
"""

import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glyph_distinctness  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from outline_decoder import OutlineDecoder  # noqa: E402
from testlib import constants  # noqa: E402

SCRATCH_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder/decoder-agent"
REPORT_NAME = "outline-decoder.json"
STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
RANDOM_SUBSET_LINES = 200
MAX_FAILURES_KEPT = 30
PYFTSUBSET_BINARY = "pyftsubset"
HB_SUBSET_BINARY = "/opt/homebrew/bin/hb-subset"
BEAD_GLYPH_PREFIX = "bead"
SUBSET_UNICODES = "--unicodes=*"
SUBSET_TOOL_PYFTSUBSET = "pyftsubset"
SUBSET_TOOL_HB_SUBSET = "hb-subset"
SHAPER_OT = "ot"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--cases-per-operator", type=int, default=300)
        parser.add_argument("--seed", type=int, default=20261223)
        parser.add_argument("--report", default=os.path.join(constants.REPORTS_DIR, REPORT_NAME))
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


class IdShaper:
    """uharfbuzz shaper that returns glyph IDs (info.codepoint) and clusters."""

    def __init__(self, font_path):
        """Load the font.

        Args:
            font_path: path of the TTF.
        """
        try:
            import uharfbuzz

            self.uharfbuzz = uharfbuzz
            with open(font_path, "rb") as font_file:
                self.font = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
            self.glyph_count = self.font.face.glyph_count
            self.glyph_names = [constants.internal_glyph_name(self.font.glyph_to_string(glyph_id))
                                for glyph_id in range(self.glyph_count)]
        except Exception as error:
            raise RuntimeError(f"IdShaper({font_path}) failed: {error}") from error

    def shape(self, text, features=None):
        """Return (glyph IDs, clusters) for one line.

        Args:
            text: input line.
            features: optional dict of feature tag -> bool.
        """
        try:
            buffer = self.uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            self.uharfbuzz.shape(self.font, buffer, features or {}, shapers=[SHAPER_OT])
            return ([info.codepoint for info in buffer.glyph_infos], [info.cluster for info in buffer.glyph_infos])
        except Exception as error:
            raise RuntimeError(f"shape({text[:60]!r}) failed: {error}") from error


def make_subset(font_path, tool, output_path):
    """Subset a font with the given tool; return None on success or an error message.

    Args:
        font_path: input TTF.
        tool: SUBSET_TOOL_PYFTSUBSET or SUBSET_TOOL_HB_SUBSET.
        output_path: output TTF path.
    """
    try:
        if tool == SUBSET_TOOL_PYFTSUBSET:
            command = [PYFTSUBSET_BINARY, font_path, SUBSET_UNICODES, f"--output-file={output_path}"]
        else:
            command = [HB_SUBSET_BINARY, font_path, SUBSET_UNICODES, "-o", output_path]
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0 or not os.path.exists(output_path):
            return f"exit {completed.returncode}: {completed.stderr.strip()[:200]}"
        return None
    except Exception as error:
        raise RuntimeError(f"make_subset failed: {error}") from error


def check_full_font(style, arguments):
    """Check outline decode == oracle == display-map decode for one style; return a result dict.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        arguments: parsed arguments of this script.
    """
    try:
        harfbuzz_arguments = test_harfbuzz.parse_arguments(
            ["--style", style, "--cases-per-operator", str(arguments.cases_per_operator), "--seed", str(arguments.seed)])
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        max_digits, display_map = testlib.load_display_map(harfbuzz_arguments.display)
        oracle = testlib.Oracle(max_digits, boundary)
        shaper = IdShaper(harfbuzz_arguments.font)
        decoder = OutlineDecoder(harfbuzz_arguments.font)
        remainder_oracle = testlib.Oracle(max_digits, boundary, division_form=constants.DIVISION_FORM_REMAINDER)
        remainder_features = {constants.REMAINDER_FORM_FEATURE_TAG: True}
        failures = []
        cases = 0
        for suite_name, lines, _ in test_harfbuzz.build_suites(harfbuzz_arguments, max_digits, boundary):
            for text in lines:
                variants = [(suite_name, None, oracle)]
                if test_harfbuzz.is_division_line(text):
                    variants.append((f"{suite_name} ss02", remainder_features, remainder_oracle))
                for label, features, line_oracle in variants:
                    cases += 1
                    glyph_ids, clusters = shaper.shape(text, features)
                    outline_text = decoder.decode(glyph_ids, clusters, text, mark_results=True)
                    map_text = testlib.decode_glyphs([shaper.glyph_names[glyph_id] for glyph_id in glyph_ids],
                                                     clusters, text, display_map, mark_results=True)
                    expected = line_oracle.render(text, mark_results=True)
                    if not outline_text == expected == map_text:
                        failures.append({"suite": label, "input": text, "oracle": expected,
                                         "outline": outline_text, "display_map": map_text})
        for glyph_name, shown in result_glyph_texts(display_map):
            cases += 1
            glyph_class = decoder.classify(shaper.glyph_names.index(glyph_name))
            if glyph_class.text != shown:
                failures.append({"suite": "result glyphs", "input": glyph_name, "oracle": shown,
                                 "outline": glyph_class.text, "display_map": shown})
        return {"cases": cases, "passed": cases - len(failures), "failures": failures[:MAX_FAILURES_KEPT],
                "failure_count": len(failures)}
    except Exception as error:
        raise RuntimeError(f"check_full_font({style}) failed: {error}") from error


def result_glyph_texts(display_map):
    """Return [(glyph name, display text)] of every result glyph drawn from components and every pending
    (sealed) glyph: what each must decode to from its outline alone (D55: barred digits, division points).
    Bead rods (ss01) are not text glyphs and are left out.

    Args:
        display_map: from testlib.load_display_map.
    """
    try:
        result_glyphs = display_map[testlib.RESULT_GLYPHS_KEY]
        return [(glyph_name, shown) for glyph_name, shown in display_map.items()
                if glyph_name != testlib.RESULT_GLYPHS_KEY
                and ((glyph_name in result_glyphs and not glyph_name.startswith(BEAD_GLYPH_PREFIX))
                     or shown == constants.DISPLAY_PENDING)]
    except Exception as error:
        raise RuntimeError(f"result_glyph_texts failed: {error}") from error


def subset_lines(style, arguments, max_digits):
    """Return the canary lines (with expectations) and random lines used on subset fonts.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        arguments: parsed arguments of this script.
        max_digits: N.
    """
    try:
        prefix = test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style])
        canary = [(prefix + source, prefix + expected) for source, expected in constants.CANARY_CASES]
        harfbuzz_arguments = test_harfbuzz.parse_arguments(
            ["--style", style, "--cases-per-operator", str(arguments.cases_per_operator), "--seed", str(arguments.seed)])
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        pool = [text for _, lines, _ in test_harfbuzz.build_suites(harfbuzz_arguments, max_digits, boundary)
                for text in lines]
        random_source = testlib.make_random_source(arguments.seed + 7)
        return canary, random_source.sample(pool, RANDOM_SUBSET_LINES)
    except Exception as error:
        raise RuntimeError(f"subset_lines failed: {error}") from error


def check_subset_font(style, tool, arguments):
    """Subset one font with one tool and check canaries plus random lines; return a result dict.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        tool: SUBSET_TOOL_PYFTSUBSET or SUBSET_TOOL_HB_SUBSET.
        arguments: parsed arguments of this script.
    """
    try:
        font_path = constants.font_paths(style)["ttf"]
        max_digits, _ = testlib.load_display_map(constants.font_paths(style)["display_map"])
        oracle = testlib.Oracle(max_digits, test_harfbuzz.STYLE_BOUNDARY[style])
        output_path = os.path.join(SCRATCH_DIR, f"{constants.font_basename(style)}-{tool}-subset.ttf")
        if os.path.exists(output_path):
            os.remove(output_path)
        problem = make_subset(font_path, tool, output_path)
        if problem:
            return {"tool": tool, "skipped": problem, "cases": 0, "passed": 0, "failures": [], "failure_count": 0}
        shaper = IdShaper(output_path)
        decoder = OutlineDecoder(output_path)
        canary, random_lines = subset_lines(style, arguments, max_digits)
        failures = []
        for source, expected_text in canary:
            glyph_ids, clusters = shaper.shape(source)
            outline_text = decoder.decode(glyph_ids, clusters, source, mark_results=True)
            expected = oracle.render(source, mark_results=True)
            plain = outline_text.replace(testlib.RESULT_OPEN, "").replace(testlib.RESULT_CLOSE, "")
            if outline_text != expected or plain != expected_text:
                failures.append({"kind": "canary", "input": source, "oracle": expected,
                                 "outline": outline_text, "expected_plain": expected_text})
        for text in random_lines:
            glyph_ids, clusters = shaper.shape(text)
            outline_text = decoder.decode(glyph_ids, clusters, text, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            if outline_text != expected:
                failures.append({"kind": "random", "input": text, "oracle": expected, "outline": outline_text})
        cases = len(canary) + len(random_lines)
        return {"tool": tool, "skipped": None, "cases": cases, "passed": cases - len(failures),
                "glyph_count": shaper.glyph_count, "failures": failures[:MAX_FAILURES_KEPT],
                "failure_count": len(failures)}
    except Exception as error:
        raise RuntimeError(f"check_subset_font({style}, {tool}) failed: {error}") from error


def main(argv=None):
    """Run all checks, write the report and return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        report = {"full": {}, "subset": {}, "distinctness": {}}
        total_failures = 0
        started = time.perf_counter()
        for style in STYLES:
            full = check_full_font(style, arguments)
            report["full"][style] = full
            total_failures += full["failure_count"]
            print(f"[{style} full font] outline == oracle == display map: {full['passed']}/{full['cases']}")
            for failure in full["failures"][:5]:
                print(f"    FAIL {failure}")
            for tool in (SUBSET_TOOL_PYFTSUBSET, SUBSET_TOOL_HB_SUBSET):
                subset = check_subset_font(style, tool, arguments)
                report["subset"][f"{style}/{tool}"] = subset
                total_failures += subset["failure_count"]
                if subset["skipped"]:
                    print(f"[{style} {tool} subset] skipped: {subset['skipped']}")
                else:
                    print(f"[{style} {tool} subset, {subset['glyph_count']} glyphs] outline == oracle: "
                          f"{subset['passed']}/{subset['cases']}")
                for failure in subset["failures"][:5]:
                    print(f"    FAIL {failure}")
            distinctness = glyph_distinctness.check_font(constants.font_paths(style)["ttf"])
            report["distinctness"][style] = distinctness
            total_failures += len(distinctness["failures"])
            print(f"[{style} glyph shapes] {glyph_distinctness.describe(distinctness)}")
        report["seconds"] = round(time.perf_counter() - started, 1)
        report["total_failures"] = total_failures
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"TOTAL failures: {total_failures} in {report['seconds']}s -> {arguments.report}")
        return 0 if total_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"test_outline_decoder main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
