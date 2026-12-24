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
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glyph_distinctness  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
import testpool  # noqa: E402
from outline_decoder import OutlineDecoder  # noqa: E402
from testlib import constants  # noqa: E402

# Per run, removed at the end of main (a concurrent run in another checkout must not delete these subsets);
# the --jobs workers inherit the directory through the environment.
SCRATCH_ENVIRONMENT_VARIABLE = "GLYPHCALC_DECODER_SCRATCH_DIR"
# A folder passed in through the variable belongs to the user and is never deleted; otherwise testlib makes (and at
# exit removes) a per-process folder, shared with the workers through the environment.
USER_SCRATCH_DIR = os.environ.get(SCRATCH_ENVIRONMENT_VARIABLE)
SCRATCH_DIR = USER_SCRATCH_DIR or testlib.scratch_dir(constants.SCRATCH_LABEL_DECODER)
os.environ[SCRATCH_ENVIRONMENT_VARIABLE] = SCRATCH_DIR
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
TASK_FULL = "full"
TASK_SUBSET = "subset"
TASK_DISTINCT = "distinct"
TASK_GLYPHS = "glyphs"
REMAINDER_FORM_SUFFIX = " ss02"
# Multi-digit division builds only (v3 item 2.1, option (c)): exact, repeating and cut decimals, and a typed
# U+2026 next to a result, which must decode outside the result (no underline) while the cut marker decodes
# inside it.
SUITE_DIV_DECODER = "div grid"
DIV_DECODER_LINES = ("1000/37=", "1/97=", "17/50=", "1/12=", "84/12=", "1/99=", "5/00=", "100/07=", "1/81=",
                     "1/97=\u2026", "1/97= \u2026", "a\u2026 1/97=", "17/50=\u2026", "\u2026 1000/37=",
                     "1/97= 1/12= 1000/37=", "12345678901234567890/77=")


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
        testpool.add_jobs_argument(parser)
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
            id_names = constants.load_glyph_id_names(font_path)
            self.glyph_names = [constants.glyph_name_for_id(glyph_id, self.font.glyph_to_string(glyph_id), id_names)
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
        shaper = IdShaper(harfbuzz_arguments.font)
        decoder = OutlineDecoder(harfbuzz_arguments.font)
        lines = full_font_lines(style, arguments)
        failures = check_full_lines(shaper, decoder, display_map, full_font_oracles(max_digits, boundary), lines)
        glyph_count, glyph_failures = check_result_glyphs(shaper, decoder, display_map)
        failures += glyph_failures
        cases = len(lines) + glyph_count
        return {"cases": cases, "passed": cases - len(failures), "failures": failures[:MAX_FAILURES_KEPT],
                "failure_count": len(failures)}
    except Exception as error:
        raise RuntimeError(f"check_full_font({style}) failed: {error}") from error


def full_font_lines(style, arguments):
    """Return the (label, line, remainder form) triples that check_full_font checks for one style, in order.

    Every suite line once as is, and every division line again with ss02 on (D55), right after it.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        arguments: parsed arguments of this script.
    """
    try:
        harfbuzz_arguments = test_harfbuzz.parse_arguments(
            ["--style", style, "--cases-per-operator", str(arguments.cases_per_operator), "--seed", str(arguments.seed)])
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        max_digits, _display_map = testlib.load_display_map(harfbuzz_arguments.display)
        suites = [(suite_name, suite_lines) for suite_name, suite_lines, _ in
                  test_harfbuzz.build_suites(harfbuzz_arguments, max_digits, boundary)]
        if getattr(max_digits, "divisor", 1) > 1:
            prefix = test_harfbuzz.sentinel_prefix(boundary)
            suites.append((SUITE_DIV_DECODER, [prefix + line for line in DIV_DECODER_LINES]))
        lines = []
        for suite_name, suite_lines in suites:
            for text in suite_lines:
                lines.append((suite_name, text, False))
                if test_harfbuzz.is_division_line(text):
                    lines.append((f"{suite_name}{REMAINDER_FORM_SUFFIX}", text, True))
        return lines
    except Exception as error:
        raise RuntimeError(f"full_font_lines({style}) failed: {error}") from error


def full_font_oracles(max_digits, boundary):
    """Return {remainder form: testlib.Oracle}: False is the decimal division form, True the ss02 form (D55).

    Args:
        max_digits: operand width of the font.
        boundary: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        return {False: testlib.Oracle(max_digits, boundary),
                True: testlib.Oracle(max_digits, boundary, division_form=constants.DIVISION_FORM_REMAINDER)}
    except Exception as error:
        raise RuntimeError(f"full_font_oracles failed: {error}") from error


def check_full_lines(shaper, decoder, display_map, oracles, lines):
    """Return the failures of outline decode == oracle == display-map decode over full_font_lines items, in order.

    Args:
        shaper: IdShaper.
        decoder: OutlineDecoder.
        display_map: display map of the font.
        oracles: from full_font_oracles.
        lines: list of (label, line, remainder form).
    """
    try:
        remainder_features = {constants.REMAINDER_FORM_FEATURE_TAG: True}
        failures = []
        for label, text, remainder_form in lines:
            glyph_ids, clusters = shaper.shape(text, remainder_features if remainder_form else None)
            outline_text = decoder.decode(glyph_ids, clusters, text, mark_results=True)
            map_text = testlib.decode_glyphs([shaper.glyph_names[glyph_id] for glyph_id in glyph_ids],
                                             clusters, text, display_map, mark_results=True)
            expected = oracles[remainder_form].render(text, mark_results=True)
            if not outline_text == expected == map_text:
                failures.append({"suite": label, "input": text, "oracle": expected,
                                 "outline": outline_text, "display_map": map_text})
        return failures
    except Exception as error:
        raise RuntimeError(f"check_full_lines failed: {error}") from error


def check_result_glyphs(shaper, decoder, display_map):
    """Return (cases, failures): every result_glyph_texts glyph must decode to its text from its outline alone.

    Args:
        shaper: IdShaper.
        decoder: OutlineDecoder.
        display_map: display map of the font.
    """
    try:
        failures = []
        glyph_texts = result_glyph_texts(display_map)
        for glyph_name, shown in glyph_texts:
            glyph_class = decoder.classify(shaper.glyph_names.index(glyph_name))
            if glyph_class.text != shown:
                failures.append({"suite": "result glyphs", "input": glyph_name, "oracle": shown,
                                 "outline": glyph_class.text, "display_map": shown})
        return len(glyph_texts), failures
    except Exception as error:
        raise RuntimeError(f"check_result_glyphs failed: {error}") from error


def result_glyph_texts(display_map):
    """Return [(glyph name, display text)] of every result glyph drawn from components and every pending
    (sealed) glyph: what each must decode to from its outline alone (D55: barred digits, division points; a
    division build's cut marker `…` and its sealed three-square form `⋯`).
    Bead rods (ss01) are not text glyphs and are left out.

    Args:
        display_map: from testlib.load_display_map.
    """
    try:
        result_glyphs = display_map[testlib.RESULT_GLYPHS_KEY]
        return [(glyph_name, shown) for glyph_name, shown in display_map.items()
                if glyph_name != testlib.RESULT_GLYPHS_KEY
                and ((glyph_name in result_glyphs and not glyph_name.startswith(BEAD_GLYPH_PREFIX))
                     or shown in (constants.DISPLAY_PENDING, constants.DISPLAY_PENDING_CUT))]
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
        sampled = random_source.sample(pool, RANDOM_SUBSET_LINES)
        if getattr(max_digits, "divisor", 1) > 1:
            # Division build: the grid's result glyphs (barred 0 / 9, the cut marker) must survive subsetting.
            sampled += [test_harfbuzz.sentinel_prefix(boundary) + line for line in DIV_DECODER_LINES]
        return canary, sampled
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


# Per-worker cache of the full-font checkers, by style (a worker may get chunks of both styles).
_FULL_FONT_WORKER = {}


def _full_font_checkers(style):
    """Return this worker's (shaper, decoder, display map, oracles) for one style, opened on first use.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        if style not in _FULL_FONT_WORKER:
            paths = constants.font_paths(style)
            max_digits, display_map = testlib.load_display_map(paths["display_map"])
            _FULL_FONT_WORKER[style] = (IdShaper(paths["ttf"]), OutlineDecoder(paths["ttf"]), display_map,
                                        full_font_oracles(max_digits, test_harfbuzz.STYLE_BOUNDARY[style]))
        return _FULL_FONT_WORKER[style]
    except Exception as error:
        raise RuntimeError(f"_full_font_checkers({style}) failed: {error}") from error


def _run_check_task(task):
    """Run one task of the sharded run in a worker and return its result.

    Args:
        task: (TASK_FULL, style, lines) -> failures of check_full_lines; (TASK_GLYPHS, style) ->
            check_result_glyphs; (TASK_SUBSET, style, tool, arguments) -> check_subset_font; (TASK_DISTINCT, style)
            -> glyph_distinctness.check_font.
    """
    try:
        kind, style = task[0], task[1]
        if kind == TASK_FULL:
            shaper, decoder, display_map, oracles = _full_font_checkers(style)
            return check_full_lines(shaper, decoder, display_map, oracles, task[2])
        if kind == TASK_GLYPHS:
            shaper, decoder, display_map, _oracles = _full_font_checkers(style)
            return check_result_glyphs(shaper, decoder, display_map)
        if kind == TASK_SUBSET:
            return check_subset_font(style, task[2], task[3])
        return glyph_distinctness.check_font(constants.font_paths(style)["ttf"])
    except Exception as error:
        raise RuntimeError(f"_run_check_task({task[0]}, {task[1]}) failed: {error}") from error


def run_checks_sharded(arguments, jobs):
    """Run every check of main in ``jobs`` workers; return {key: result} with the results main would compute.

    Keys: (TASK_FULL, style) -> check_full_font dict, (TASK_SUBSET, style, tool) -> check_subset_font dict,
    (TASK_DISTINCT, style) -> glyph_distinctness.check_font dict. The full-font lines are cut into
    contiguous chunks whose failures are concatenated in order (then the result-glyph failures), so the dict
    equals the sequential one.

    Args:
        arguments: parsed arguments of this script.
        jobs: worker count.
    """
    try:
        tasks, keys = [], []
        # The long single tasks (glyph shapes, pyftsubset) go first so they do not end the run alone.
        for style in STYLES:
            tasks.append((TASK_DISTINCT, style))
            keys.append((TASK_DISTINCT, style))
            for tool in (SUBSET_TOOL_PYFTSUBSET, SUBSET_TOOL_HB_SUBSET):
                tasks.append((TASK_SUBSET, style, tool, arguments))
                keys.append((TASK_SUBSET, style, tool))
        line_counts = {}
        for style in STYLES:
            lines = full_font_lines(style, arguments)
            line_counts[style] = len(lines)
            for chunk in testpool.split_chunks(lines, jobs):
                tasks.append((TASK_FULL, style, chunk))
                keys.append((TASK_FULL, style))
            tasks.append((TASK_GLYPHS, style))
            keys.append((TASK_GLYPHS, style))
        results = {}
        failures_by_style = {style: [] for style in STYLES}
        for key, result in zip(keys, testpool.map_ordered(_run_check_task, tasks, jobs)):
            if key[0] == TASK_FULL:
                failures_by_style[key[1]].extend(result)
            elif key[0] == TASK_GLYPHS:
                results[key] = result
            else:
                results[key] = result
        for style in STYLES:
            glyph_count, glyph_failures = results.pop((TASK_GLYPHS, style))
            failures = failures_by_style[style] + glyph_failures
            cases = line_counts[style] + glyph_count
            results[(TASK_FULL, style)] = {"cases": cases, "passed": cases - len(failures),
                                           "failures": failures[:MAX_FAILURES_KEPT], "failure_count": len(failures)}
        return results
    except Exception as error:
        raise RuntimeError(f"run_checks_sharded failed: {error}") from error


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
        jobs = testpool.resolve_jobs(arguments.jobs)
        precomputed = run_checks_sharded(arguments, jobs) if jobs > 1 else {}
        for style in STYLES:
            full = precomputed[(TASK_FULL, style)] if precomputed else check_full_font(style, arguments)
            report["full"][style] = full
            total_failures += full["failure_count"]
            print(f"[{style} full font] outline == oracle == display map: {full['passed']}/{full['cases']}")
            for failure in full["failures"][:5]:
                print(f"    FAIL {failure}")
            for tool in (SUBSET_TOOL_PYFTSUBSET, SUBSET_TOOL_HB_SUBSET):
                subset = precomputed[(TASK_SUBSET, style, tool)] if precomputed \
                    else check_subset_font(style, tool, arguments)
                report["subset"][f"{style}/{tool}"] = subset
                total_failures += subset["failure_count"]
                if subset["skipped"]:
                    print(f"[{style} {tool} subset] skipped: {subset['skipped']}")
                else:
                    print(f"[{style} {tool} subset, {subset['glyph_count']} glyphs] outline == oracle: "
                          f"{subset['passed']}/{subset['cases']}")
                for failure in subset["failures"][:5]:
                    print(f"    FAIL {failure}")
            distinctness = precomputed[(TASK_DISTINCT, style)] if precomputed \
                else glyph_distinctness.check_font(constants.font_paths(style)["ttf"])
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
    finally:
        if USER_SCRATCH_DIR is None:
            shutil.rmtree(SCRATCH_DIR, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
