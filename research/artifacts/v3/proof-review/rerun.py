#!/usr/bin/env python3
"""Re-run the author's + / - proof and a fresh model validation on any GlyphCalc TTF (review copy).

Usage:
    python3 rerun.py --proof-dir DIR --ttf FONT.ttf --display FONT.display.json --width 3 \
        [--frame W] [--diagonal] [--validate-samples K] [--max-inputs M] [--trace T] [--seed S] --out OUT.json

For every shape of the slice (the author's spec.slice_shapes; overflow shapes when --frame is given):
1. PROVE: the author's prove_addsub.prove_shape, run through ReachableFontModel (review_common),
   plus the invariant the author never checks: every final cell's guards partition the path guard.
2. VALIDATE (if --validate-samples or --max-inputs > 0): the symbolic result evaluated at assignments
   (all of them when the shape has <= --max-inputs inputs, else the two corners plus K seeded random
   ones, with a seed that differs from the author's) is compared glyph for glyph with uharfbuzz, and
   the decoded uharfbuzz text with ``line + str(int(A) op int(B))`` computed here (no testlib, no spec).
3. TRACE (if --trace > 0): T seeded random slice lines compared with uharfbuzz after EVERY rlig
   lookup (HarfBuzz "end lookup N" messages), using the review's own message handler.

Every exception fails the run (exit 2); a refuted shape or any disagreement exits 1.
"""

import argparse
import itertools
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import review_common  # noqa: E402

RADIX = 10
PLUS = "+"
OPERATORS = ("+", "-", "\u2212")
END_LOOKUP_PREFIX = "end lookup "
GPOS_START_PREFIX = "start table GPOS"
VERDICT_PROVEN = "PROVEN"
EXAMPLE_LIMIT = 5


def expected_display(line, frame):
    """Return the text the font must show for ``A op B =`` (computed with Python integers).

    Args:
        line: the typed line, ending with '='.
        frame: W, or None for no overflow limit.
    """
    try:
        body = line[:-1]
        for operator_char in OPERATORS:
            if operator_char in body:
                left_text, right_text = body.split(operator_char)
                break
        else:
            raise ValueError(f"no operator in {line!r}")
        if frame is not None and max(len(left_text), len(right_text)) > frame:
            return line
        left_value, right_value = int(left_text), int(right_text)
        result = left_value + right_value if operator_char == PLUS else left_value - right_value
        return line + str(result)
    except Exception as error:
        raise RuntimeError(f"expected_display({line!r}) failed: {error}") from error


class HarfBuzzShaper:
    """uharfbuzz shaping returning glyph ids, with optional per-lookup snapshots."""

    def __init__(self, ttf_path):
        """Load the font.

        Args:
            ttf_path: font path.
        """
        try:
            import uharfbuzz

            self.uharfbuzz = uharfbuzz
            with open(ttf_path, "rb") as font_file:
                self.font = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        except Exception as error:
            raise RuntimeError(f"HarfBuzzShaper({ttf_path}) failed: {error}") from error

    def shape(self, text, trace=False):
        """Return (glyph ids, snapshots by lookup index or None).

        Args:
            text: the line.
            trace: record the buffer after every GSUB lookup.
        """
        try:
            buffer = self.uharfbuzz.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            snapshots = {} if trace else None
            stages = []
            if trace:
                def on_message(message):
                    """Record the buffer at each GSUB 'end lookup N' (stop at the GPOS table).

                    Args:
                        message: HarfBuzz message.
                    """
                    try:
                        if message.startswith(GPOS_START_PREFIX):
                            stages.append(message)
                        if message.startswith(END_LOOKUP_PREFIX) and not stages:
                            index = int(message[len(END_LOOKUP_PREFIX):].split()[0])
                            if index in snapshots:
                                raise ValueError(f"lookup {index} reported twice")
                            snapshots[index] = [info.codepoint for info in buffer.glyph_infos]
                        return True
                    except Exception as error:
                        raise RuntimeError(f"on_message failed: {error}") from error

                buffer.set_message_func(on_message)
            self.uharfbuzz.shape(self.font, buffer, {}, shapers=["ot"])
            return [info.codepoint for info in buffer.glyph_infos], snapshots
        except Exception as error:
            raise RuntimeError(f"HarfBuzzShaper.shape({text[:40]!r}) failed: {error}") from error


def assignments(shape, max_inputs, samples, seed):
    """Yield all assignments, or the two corners plus ``samples`` seeded random ones.

    Args:
        shape: author's Shape.
        max_inputs: exhaustive limit.
        samples: random sample count above the limit.
        seed: seed.
    """
    try:
        if RADIX ** shape.variable_count <= max_inputs:
            yield from itertools.product(range(RADIX), repeat=shape.variable_count)
            return
        source = random.Random(f"review-{seed}-{shape.label()}")
        yield tuple([0] * shape.variable_count)
        yield tuple([RADIX - 1] * shape.variable_count)
        for _index in range(samples):
            yield tuple(source.randrange(RADIX) for _level in range(shape.variable_count))
    except Exception as error:
        raise RuntimeError(f"assignments failed: {error}") from error


def evaluate_glyphs(manager, paths, assignment):
    """Return the model's glyph ids at one assignment, requiring exactly one glyph per cell.

    Args:
        manager: MddManager.
        paths: final paths.
        assignment: digits by level.
    """
    try:
        covering = [path for path in paths if manager.evaluate(path.guard, assignment)]
        if len(covering) != 1:
            raise ValueError(f"{len(covering)} paths cover the assignment")
        glyphs = []
        for cell in covering[0].cells:
            chosen = [glyph_id for glyph_id, guard in cell.items() if manager.evaluate(guard, assignment)]
            if len(chosen) != 1:
                raise ValueError(f"a cell resolves to {len(chosen)} glyphs")
            glyphs.append(chosen[0])
        return glyphs
    except Exception as error:
        raise RuntimeError(f"evaluate_glyphs failed: {error}") from error


def trace_check(model, shaper, shapes, count, seed):
    """Compare model and uharfbuzz after every rlig lookup on seeded random slice lines.

    Args:
        model: FontModel.
        shaper: HarfBuzzShaper.
        shapes: shapes to draw lines from.
        count: number of lines.
        seed: seed.
    """
    try:
        source = random.Random(f"review-trace-{seed}")
        disagreements, examples = 0, []
        for _index in range(count):
            shape = source.choice(shapes)
            line = shape.text_of([source.randrange(RADIX) for _level in range(shape.variable_count)])
            model_snapshots = {}

            def observer(lookup_index, glyph_ids):
                """Record the model buffer after one lookup.

                Args:
                    lookup_index: lookup index.
                    glyph_ids: glyph ids.
                """
                try:
                    model_snapshots[lookup_index] = list(glyph_ids)
                except Exception as error:
                    raise RuntimeError(f"observer failed: {error}") from error

            model_glyphs = model.shape_concrete(line, observer)
            harfbuzz_glyphs, harfbuzz_snapshots = shaper.shape(line, trace=True)
            if set(harfbuzz_snapshots) != set(model.feature_lookups):
                raise ValueError(f"HarfBuzz reported lookups {sorted(harfbuzz_snapshots)}")
            differing = [index for index in model.feature_lookups
                         if harfbuzz_snapshots[index] != model_snapshots[index]]
            if differing or model_glyphs != harfbuzz_glyphs:
                disagreements += 1
                if len(examples) < EXAMPLE_LIMIT:
                    examples.append({"line": line, "first_differing_lookup": differing[:1]})
        return disagreements, examples
    except Exception as error:
        raise RuntimeError(f"trace_check failed: {error}") from error


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--proof-dir", default=review_common.DEFAULT_PROOF_DIR)
        parser.add_argument("--ttf", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--width", type=int, required=True)
        parser.add_argument("--frame", type=int, help="W of a small-frame font (adds the overflow shapes)")
        parser.add_argument("--diagonal", action="store_true")
        parser.add_argument("--validate-samples", type=int, default=0)
        parser.add_argument("--max-inputs", type=int, default=0)
        parser.add_argument("--trace", type=int, default=0)
        parser.add_argument("--seed", type=int, default=777013)
        parser.add_argument("--out", required=True)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run proof, validation and trace; write the JSON report; return the exit code.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        gsub_model, mdd, spec, prove_addsub = review_common.load_proof_package(arguments.proof_dir)
        started = time.perf_counter()
        model = review_common.reachable_model_class(gsub_model)(arguments.ttf)
        display_map = prove_addsub.load_display(arguments.display)
        validating = bool(arguments.validate_samples or arguments.max_inputs)
        shaper = HarfBuzzShaper(arguments.ttf) if (validating or arguments.trace) else None
        shapes = spec.slice_shapes(arguments.width, arguments.frame)
        if arguments.diagonal:
            shapes = [shape for shape in shapes if shape.left_length == shape.right_length == arguments.width]
        reports, examples = [], []
        totals = {"checked": 0, "glyph_mismatches": 0, "text_mismatches": 0, "broken_cells": 0}
        for shape in shapes:
            report, (manager, paths, _specification) = prove_addsub.prove_shape(model, display_map, shape,
                                                                               keep_paths=True)
            broken = review_common.check_cell_partitions(manager, paths, mdd.FALSE)
            totals["broken_cells"] += broken
            checked = glyph_mismatches = text_mismatches = 0
            if validating:
                for assignment in assignments(shape, arguments.max_inputs, arguments.validate_samples,
                                              arguments.seed):
                    text = shape.text_of(assignment)
                    model_glyphs = evaluate_glyphs(manager, paths, assignment)
                    harfbuzz_glyphs, _snapshots = shaper.shape(text)
                    shown = "".join(prove_addsub.display_text(model, display_map, glyph_id)
                                    for glyph_id in harfbuzz_glyphs)
                    checked += 1
                    if model_glyphs != harfbuzz_glyphs:
                        glyph_mismatches += 1
                        if len(examples) < EXAMPLE_LIMIT:
                            examples.append({"text": text, "kind": "model vs harfbuzz"})
                    if shown != expected_display(text, arguments.frame):
                        text_mismatches += 1
                        if len(examples) < EXAMPLE_LIMIT:
                            examples.append({"text": text, "kind": "harfbuzz vs python", "shown": shown})
            totals["checked"] += checked
            totals["glyph_mismatches"] += glyph_mismatches
            totals["text_mismatches"] += text_mismatches
            brief = {"shape": report["shape"], "verdict": report["verdict"], "paths": report["paths"],
                     "inputs": report["inputs"], "broken_cells": broken, "checked": checked,
                     "glyph_mismatches": glyph_mismatches, "text_mismatches": text_mismatches,
                     "max_cell_nodes": report["max_cell_nodes"], "seconds": report["seconds"]}
            for key in ("counterexample_text", "counterexample_model", "counterexample_expected"):
                if key in report:
                    brief[key] = report[key]
            reports.append(brief)
            print(json.dumps(brief, ensure_ascii=False), flush=True)
        trace_disagreements, trace_examples = 0, []
        if arguments.trace:
            trace_disagreements, trace_examples = trace_check(model, shaper, shapes, arguments.trace,
                                                              arguments.seed)
        proven = all(report["verdict"] == VERDICT_PROVEN for report in reports)
        summary = {
            "proof_dir": os.path.abspath(arguments.proof_dir),
            "ttf": os.path.abspath(arguments.ttf),
            "frame": arguments.frame,
            "width": arguments.width,
            "diagonal": arguments.diagonal,
            "seed": arguments.seed,
            "harfbuzz": shaper.uharfbuzz.version_string() if shaper else None,
            "shapes": len(reports),
            "inputs_covered": sum(report["inputs"] for report in reports),
            "proof_verdict": VERDICT_PROVEN if proven else "REFUTED",
            "refuted_shapes": [report["shape"] for report in reports if report["verdict"] != VERDICT_PROVEN],
            "max_paths": max(report["paths"] for report in reports),
            "max_cell_nodes": max(report["max_cell_nodes"] for report in reports),
            "validation": totals,
            "validation_examples": examples,
            "trace_lines": arguments.trace,
            "trace_lookups_compared": arguments.trace * len(model.feature_lookups),
            "trace_disagreements": trace_disagreements,
            "trace_examples": trace_examples,
            "seconds": round(time.perf_counter() - started, 1),
            "per_shape": reports,
        }
        os.makedirs(os.path.dirname(os.path.abspath(arguments.out)), exist_ok=True)
        with open(arguments.out, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({key: value for key, value in summary.items() if key != "per_shape"}, ensure_ascii=False))
        clean = (proven and totals["glyph_mismatches"] == 0 and totals["text_mismatches"] == 0
                 and totals["broken_cells"] == 0 and trace_disagreements == 0)
        return 0 if clean else 1
    except Exception as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
