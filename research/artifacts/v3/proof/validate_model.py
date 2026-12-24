#!/usr/bin/env python3
"""Validate the GSUB model (gsub_model.py) against the real shaper, uharfbuzz.

Usage:
    python3 research/artifacts/v3/proof/validate_model.py --frame 3 --width 3 --trace 3000
    python3 research/artifacts/v3/proof/validate_model.py --frame 8 --width 8 --samples 20000

Two checks, both glyph for glyph (glyph ids of the same font file):

1. FINAL (every shaping of the slice). For each shape the symbolic result of prove_addsub is
   evaluated at every digit assignment (exhaustively when the shape has at most --max-inputs
   inputs, else at --samples seeded random assignments plus the corner assignments 0...0 and
   9...9) and compared with uharfbuzz's output for that line. The same line is also decoded and
   compared with testlib's Oracle (end to end) -- which, with the proof, shows the MDD
   specification and the oracle agree on every input checked.
2. TRACE (per pass). For --trace random lines (half from the slice, half from testlib's broader
   generators: decimals, signed chains, x, /, surrounding text) the concrete model and uharfbuzz
   are compared after EVERY top-level lookup (HarfBuzz buffer messages "end lookup N").

Writes results/validate_<font>_n<width>.json. Uses at most --workers processes (default 2).
"""

import argparse
import itertools
import json
import multiprocessing
import operator
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import build_fonts  # noqa: E402
import gsub_model  # noqa: E402
import prove_addsub  # noqa: E402
import spec  # noqa: E402
import testlib  # noqa: E402

END_LOOKUP_PREFIX = "end lookup "
DEFAULT_MAX_INPUTS = 1_000_000
DEFAULT_SAMPLES = 20_000
DEFAULT_SEED = 20261223
EXAMPLE_LIMIT = 5
BROAD_PREFIXES = ("", " ", "x ", "a=", "Total: ", "1 ", "=")
BROAD_SUFFIXES = ("", " ", " 2+2=", "5", ".", " ok")
WORKER_STATE = {}


class Shaper:
    """uharfbuzz shaping of one font, returning glyph ids, with optional per-lookup snapshots."""

    def __init__(self, ttf_path):
        """Load the font.

        Args:
            ttf_path: path of the TTF.
        """
        try:
            import uharfbuzz

            self.uharfbuzz = uharfbuzz
            with open(ttf_path, "rb") as font_file:
                self.face = uharfbuzz.Face(font_file.read())
            self.font = uharfbuzz.Font(self.face)
        except Exception as error:
            raise RuntimeError(f"Shaper({ttf_path}) failed: {error}") from error

    def shape(self, text, trace=False):
        """Return (glyph ids, success flag, {lookup index: glyph ids after it} or None).

        Args:
            text: the line.
            trace: record the buffer after every top-level lookup.
        """
        try:
            buffer = self.uharfbuzz.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            snapshots = {} if trace else None
            if trace:
                def on_message(message):
                    """Record the buffer at every 'end lookup N' message.

                    Args:
                        message: HarfBuzz debug message.
                    """
                    try:
                        if message.startswith(END_LOOKUP_PREFIX):
                            lookup_index = int(message[len(END_LOOKUP_PREFIX):].split()[0])
                            snapshots[lookup_index] = [info.codepoint for info in buffer.glyph_infos]
                        return True
                    except Exception as error:
                        raise RuntimeError(f"on_message failed: {error}") from error

                buffer.set_message_func(on_message)
            succeeded = True
            try:
                self.uharfbuzz.shape(self.font, buffer, {}, shapers=[testlib.HB_OT_SHAPER])
            except (MemoryError, RuntimeError):
                succeeded = False
            return [info.codepoint for info in buffer.glyph_infos], succeeded, snapshots
        except Exception as error:
            raise RuntimeError(f"Shaper.shape({text[:40]!r}) failed: {error}") from error


class FastEvaluator:
    """Evaluates the final symbolic paths of one shape at concrete assignments."""

    def __init__(self, manager, paths):
        """Pre-split constant and mixed cells.

        Args:
            manager: MddManager.
            paths: final paths.
        """
        try:
            self.manager = manager
            self.compiled = []
            for path in paths:
                cells = []
                for cell in path.cells:
                    if len(cell) == 1:
                        cells.append((next(iter(cell)), None))
                    else:
                        cells.append((None, list(cell.items())))
                self.compiled.append((path.guard, cells))
        except Exception as error:
            raise RuntimeError(f"FastEvaluator init failed: {error}") from error

    def glyphs(self, assignment):
        """Return the glyph ids for one assignment.

        Args:
            assignment: digit per level.
        """
        try:
            evaluate = self.manager.evaluate
            for path_guard, cells in self.compiled:
                if len(self.compiled) > 1 and not evaluate(path_guard, assignment):
                    continue
                result = []
                for constant, choices in cells:
                    if choices is None:
                        result.append(constant)
                        continue
                    for glyph_id, guard in choices:
                        if evaluate(guard, assignment):
                            result.append(glyph_id)
                            break
                    else:
                        raise ValueError("no glyph of a cell holds under the assignment")
                return result
            raise ValueError("no path covers the assignment")
        except Exception as error:
            raise RuntimeError(f"FastEvaluator.glyphs failed: {error}") from error


def font_choice(arguments):
    """Return (ttf path, display path, font label, frame W, widths for the oracle).

    Args:
        arguments: parsed arguments.
    """
    try:
        if arguments.ttf:
            if not (arguments.display and arguments.label and arguments.frame):
                raise ValueError("--ttf needs --display, --label and --frame")
            return (os.path.abspath(arguments.ttf), os.path.abspath(arguments.display), arguments.label,
                    arguments.frame, testlib.default_widths())
        if arguments.shipped:
            frame = pc.constants.DEFAULT_ADDSUB_DIGITS
            return pc.SHIPPED_TTF_PATH, pc.SHIPPED_DISPLAY_PATH, pc.SHIPPED_LABEL, frame, testlib.default_widths()
        ttf_path, display_path = build_fonts.ensure_font(arguments.frame, tier1=arguments.tier1)
        widths = testlib.OperandWidths(pc.constants.DEFAULT_MAX_DIGITS, arguments.frame)
        return ttf_path, display_path, build_fonts.font_label(arguments.frame, arguments.tier1), arguments.frame, widths
    except Exception as error:
        raise RuntimeError(f"font_choice failed: {error}") from error


def worker_init(ttf_path, display_path, widths_tuple):
    """Load the model, shaper, display map and oracle once per worker process.

    Args:
        ttf_path: TTF path.
        display_path: display map path.
        widths_tuple: (N, W) for the oracle.
    """
    try:
        WORKER_STATE["model"] = gsub_model.FontModel(ttf_path, display_path)
        WORKER_STATE["shaper"] = Shaper(ttf_path)
        WORKER_STATE["display"] = prove_addsub.load_display(display_path)
        WORKER_STATE["oracle"] = testlib.Oracle(testlib.OperandWidths(*widths_tuple))
        WORKER_STATE["qmark"] = prove_addsub.display_has_qmark(display_path)
    except Exception as error:
        raise RuntimeError(f"worker_init failed: {error}") from error


def decode(glyph_ids):
    """Return the displayed text of a glyph id list (worker state's model and display map).

    Args:
        glyph_ids: glyph ids.
    """
    try:
        model = WORKER_STATE["model"]
        display_map = WORKER_STATE["display"]
        return "".join(prove_addsub.display_text(model, display_map, glyph_id) for glyph_id in glyph_ids)
    except Exception as error:
        raise RuntimeError(f"decode failed: {error}") from error


def assignments_of(shape, max_inputs, samples, seed):
    """Yield the assignments to check: all of them, or a seeded sample plus the two corners.

    Args:
        shape: spec.Shape.
        max_inputs: exhaustive limit.
        samples: sample size above the limit.
        seed: random seed.
    """
    try:
        if pc.RADIX ** shape.variable_count <= max_inputs:
            yield from itertools.product(range(pc.RADIX), repeat=shape.variable_count)
            return
        random_source = random.Random(f"{seed}-{shape.label()}")
        yield tuple([0] * shape.variable_count)
        yield tuple([pc.RADIX - 1] * shape.variable_count)
        for _index in range(samples):
            yield tuple(random_source.randrange(pc.RADIX) for _level in range(shape.variable_count))
    except Exception as error:
        raise RuntimeError(f"assignments_of failed: {error}") from error


def validate_shape(job):
    """Check one shape's symbolic result against uharfbuzz and the oracle; return a report.

    Args:
        job: (shape constructor arguments, max inputs, samples, seed).
    """
    try:
        shape_arguments, max_inputs, samples, seed = job
        shape = spec.Shape(*shape_arguments)
        model, shaper, oracle = WORKER_STATE["model"], WORKER_STATE["shaper"], WORKER_STATE["oracle"]
        started = time.perf_counter()
        proof_report, (manager, paths, _specification) = prove_addsub.prove_shape(
            model, WORKER_STATE["display"], shape, keep_paths=True)
        evaluator = FastEvaluator(manager, paths)
        checked = glyph_mismatches = oracle_mismatches = aborted = 0
        examples = []
        for assignment in assignments_of(shape, max_inputs, samples, seed):
            text = shape.text_of(assignment)
            model_glyphs = evaluator.glyphs(assignment)
            harfbuzz_glyphs, succeeded, _snapshots = shaper.shape(text)
            checked += 1
            if not succeeded:
                aborted += 1
            if model_glyphs != harfbuzz_glyphs:
                glyph_mismatches += 1
                if len(examples) < EXAMPLE_LIMIT:
                    examples.append({"text": text, "model": decode(model_glyphs), "harfbuzz": decode(harfbuzz_glyphs)})
            expected = oracle.render(text, mark_qmark=WORKER_STATE["qmark"])
            if decode(harfbuzz_glyphs) != expected:
                oracle_mismatches += 1
                if len(examples) < EXAMPLE_LIMIT:
                    examples.append({"text": text, "oracle": expected, "harfbuzz": decode(harfbuzz_glyphs)})
        return {
            "shape": shape.label(),
            "proof_verdict": proof_report[pc.KEY_VERDICT],
            "exhaustive": pc.RADIX ** shape.variable_count <= max_inputs,
            "checked": checked,
            "glyph_mismatches_model_vs_harfbuzz": glyph_mismatches,
            "text_mismatches_harfbuzz_vs_oracle": oracle_mismatches,
            "harfbuzz_aborts": aborted,
            "examples": examples,
            pc.KEY_SECONDS: round(time.perf_counter() - started, 2),
        }
    except Exception as error:
        raise RuntimeError(f"validate_shape failed: {error}") from error


def broad_line(random_source, widths, cmap):
    """Return one random line beyond the slice (decimals, chains, x, /, context), or None.

    Args:
        random_source: random.Random.
        widths: OperandWidths.
        cmap: code point -> glyph id of the font.
    """
    try:
        kind = random_source.randrange(3)
        if kind == 0:
            body = testlib.random_chain_expression(random_source, widths, integer_cap=widths.addsub + 1)
        else:
            body = testlib.random_expression(random_source, 4, testlib.ALL_OPERATOR_CHARS)
        line = random_source.choice(BROAD_PREFIXES) + body + random_source.choice(BROAD_SUFFIXES)
        if all(ord(character) in cmap for character in line):
            return line
        return None
    except Exception as error:
        raise RuntimeError(f"broad_line failed: {error}") from error


def trace_line(line):
    """Compare model and uharfbuzz after every top-level lookup for one line; return a report.

    Args:
        line: the text.
    """
    try:
        model, shaper = WORKER_STATE["model"], WORKER_STATE["shaper"]
        model_snapshots = {}

        def observer(lookup_index, glyph_ids):
            """Record the model buffer after one lookup.

            Args:
                lookup_index: lookup index.
                glyph_ids: buffer glyph ids.
            """
            try:
                model_snapshots[lookup_index] = list(glyph_ids)
            except Exception as error:
                raise RuntimeError(f"observer failed: {error}") from error

        model_glyphs = model.shape_concrete(line, observer)
        harfbuzz_glyphs, succeeded, harfbuzz_snapshots = shaper.shape(line, trace=True)
        first_difference = None
        for lookup_index in model.feature_lookups:
            if harfbuzz_snapshots.get(lookup_index) != model_snapshots.get(lookup_index):
                first_difference = lookup_index
                break
        return {"line": line, "agree": first_difference is None and model_glyphs == harfbuzz_glyphs,
                "first_differing_lookup": first_difference, "harfbuzz_ok": succeeded,
                "lookups_compared": len(model.feature_lookups)}
    except Exception as error:
        raise RuntimeError(f"trace_line({line[:40]!r}) failed: {error}") from error


def trace_lines(arguments, widths, shapes, cmap):
    """Return the lines of the per-pass trace check (half slice, half broad).

    Args:
        arguments: parsed arguments.
        widths: OperandWidths.
        shapes: shapes of the slice.
        cmap: font cmap (code point -> glyph id).
    """
    try:
        random_source = random.Random(arguments.seed)
        lines = []
        while len(lines) < arguments.trace:
            if len(lines) % 2 == 0:
                shape = random_source.choice(shapes)
                assignment = [random_source.randrange(pc.RADIX) for _level in range(shape.variable_count)]
                lines.append(shape.text_of(assignment))
            else:
                line = broad_line(random_source, widths, cmap)
                if line is not None:
                    lines.append(line)
        return lines
    except Exception as error:
        raise RuntimeError(f"trace_lines failed: {error}") from error


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frame", type=int)
        parser.add_argument("--shipped", action="store_true")
        parser.add_argument("--tier1", type=int, default=None, help="with --frame: tiered build with this W1 < W")
        parser.add_argument("--width", type=int, required=True)
        parser.add_argument("--no-overflow", action="store_true")
        parser.add_argument("--diagonal", action="store_true", help="only the shapes |A| = |B| = width")
        parser.add_argument("--max-inputs", type=int, default=DEFAULT_MAX_INPUTS)
        parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
        parser.add_argument("--trace", type=int, default=0)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--workers", type=int, default=2)
        parser.add_argument("--ttf", help="validate this TTF instead (needs --display, --label and --frame)")
        parser.add_argument("--display", help="display map (*.display.json) of --ttf")
        parser.add_argument("--label", help="font label of --ttf in the report and the file name")
        parser.add_argument("--output")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run both checks; write the report; exit 1 on any disagreement.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        ttf_path, display_path, font_label, frame, widths = font_choice(arguments)
        overflow_width = None if (arguments.no_overflow or arguments.shipped or arguments.ttf) else frame
        qmark = prove_addsub.display_has_qmark(display_path)
        shapes = spec.slice_shapes(arguments.width, overflow_width, qmark=qmark)
        if arguments.diagonal:
            shapes = [shape for shape in shapes if shape.left_length == shape.right_length == arguments.width]
        jobs = [((shape.left_length, shape.right_length, shape.operator_char, overflow_width, qmark),
                 arguments.max_inputs, arguments.samples, arguments.seed) for shape in shapes]
        started = time.perf_counter()
        initializer_arguments = (ttf_path, display_path, (int(widths), widths.addsub))
        workers = max(1, min(arguments.workers, 2))
        with multiprocessing.Pool(workers, initializer=worker_init, initargs=initializer_arguments) as pool:
            shape_reports = []
            for report in pool.imap_unordered(validate_shape, jobs):
                shape_reports.append(report)
                print(json.dumps({key: value for key, value in report.items() if key != "examples"}), flush=True)
            final_seconds = time.perf_counter() - started
            trace_reports = []
            if arguments.trace:
                worker_init(*initializer_arguments)
                lines = trace_lines(arguments, widths, shapes, WORKER_STATE["model"].cmap)
                trace_reports = pool.map(trace_line, lines, chunksize=50)
        disagreeing_traces = [report for report in trace_reports if not report["agree"]]
        final_ok = all(report["glyph_mismatches_model_vs_harfbuzz"] == 0
                       and report["text_mismatches_harfbuzz_vs_oracle"] == 0 for report in shape_reports)
        summary = {
            pc.KEY_FONT: font_label,
            "frame_W": frame,
            pc.KEY_WIDTH: arguments.width,
            "diagonal_only": arguments.diagonal,
            "samples_per_large_shape": arguments.samples,
            "harfbuzz": __import__("uharfbuzz").version_string(),
            "final_check_shapes": len(shape_reports),
            "final_check_inputs": sum(report["checked"] for report in shape_reports),
            "final_check_exhaustive_shapes": sum(1 for report in shape_reports if report["exhaustive"]),
            "final_glyph_mismatches": sum(report["glyph_mismatches_model_vs_harfbuzz"] for report in shape_reports),
            "final_oracle_mismatches": sum(report["text_mismatches_harfbuzz_vs_oracle"] for report in shape_reports),
            "final_harfbuzz_aborts": sum(report["harfbuzz_aborts"] for report in shape_reports),
            "final_seconds": round(final_seconds, 1),
            "trace_lines": len(trace_reports),
            "trace_lines_beyond_slice": sum(1 for index in range(len(trace_reports)) if index % 2 == 1),
            "trace_lookups_compared": sum(report["lookups_compared"] for report in trace_reports),
            "trace_disagreements": len(disagreeing_traces),
            "trace_disagreement_examples": disagreeing_traces[:EXAMPLE_LIMIT],
            pc.KEY_SECONDS: round(time.perf_counter() - started, 1),
            pc.KEY_PEAK_RSS_MB: prove_addsub.peak_rss_mb(),
            pc.KEY_VERDICT: pc.VERDICT_AGREE if final_ok and not disagreeing_traces else pc.VERDICT_DISAGREE,
            pc.KEY_SHAPES: sorted(shape_reports, key=operator.itemgetter("shape")),
        }
        suffix = "_diagonal" if arguments.diagonal else ""
        output = arguments.output or os.path.join(pc.RESULTS_DIR,
                                                  f"validate_{font_label}_n{arguments.width}{suffix}.json")
        os.makedirs(os.path.dirname(output), exist_ok=True)
        with open(output, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({key: value for key, value in summary.items()
                          if key not in (pc.KEY_SHAPES, "trace_disagreement_examples")}))
        return 0 if summary[pc.KEY_VERDICT] == pc.VERDICT_AGREE else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
