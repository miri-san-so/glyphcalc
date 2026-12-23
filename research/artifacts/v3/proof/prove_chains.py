#!/usr/bin/env python3
"""Prove the extended slice (spec_chain.py): signed, decimal + / - chains of 2..M operands.

Usage:
    python3 research/artifacts/v3/proof/prove_chains.py --frame 3 --operands 3 --integer 2 --fraction 1

Every shape with 2..--operands operands, integer parts of 1..--integer digits, fractions of
0..--fraction digits, every operator sequence over + - U+2212 and every leading sign (none, '-',
U+2212) is proven with prove_addsub.prove_shape (same model, same check). Shapes the oracle rejects
(the hyphen guard, ...) are proven to show nothing. With --validate K, K seeded random lines per
shape are also shaped by uharfbuzz and compared glyph for glyph with the model and, decoded, with
testlib's Oracle. Writes results/chains_<font>_m<M>_i<I>_f<F>.json.
"""

import argparse
import itertools
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import build_fonts  # noqa: E402
import gsub_model  # noqa: E402
import prove_addsub  # noqa: E402
import spec_chain  # noqa: E402
import testlib  # noqa: E402
import validate_model  # noqa: E402

SIGN_CHOICES = (None, pc.constants.CHAR_HYPHEN, pc.constants.CHAR_MINUS)


def chain_shapes(oracle, max_operands, integer_digits, fraction_digits):
    """Return every chain shape of the extended slice.

    Args:
        oracle: testlib Oracle.
        max_operands: largest operand count (2..M).
        integer_digits: largest integer-part length.
        fraction_digits: largest fraction length.
    """
    try:
        operand_layouts = [(integer, fraction) for integer in range(1, integer_digits + 1)
                           for fraction in range(fraction_digits + 1)]
        shapes = []
        for operand_count in range(2, max_operands + 1):
            for operands in itertools.product(operand_layouts, repeat=operand_count):
                for operators in itertools.product(pc.OPERATOR_CHARS, repeat=operand_count - 1):
                    for sign_char in SIGN_CHOICES:
                        shapes.append(spec_chain.ChainShape(operands, operators, sign_char, oracle))
        return shapes
    except Exception as error:
        raise RuntimeError(f"chain_shapes failed: {error}") from error


def validate_samples(model, shaper, oracle, display_map, shape, manager, paths, count, seed):
    """Compare model, uharfbuzz and the oracle on ``count`` random lines of one shape.

    Args:
        model: FontModel.
        shaper: validate_model.Shaper.
        oracle: testlib Oracle.
        display_map: internal name -> text.
        shape: ChainShape.
        manager: MddManager of the shape's proof.
        paths: final symbolic paths.
        count: number of lines.
        seed: random seed.
    """
    try:
        evaluator = validate_model.FastEvaluator(manager, paths)
        random_source = random.Random(f"{seed}-{shape.label()}")
        glyph_mismatches = oracle_mismatches = 0
        examples = []
        for _index in range(count):
            assignment = [random_source.randrange(pc.RADIX) for _level in range(shape.variable_count)]
            text = shape.text_of(assignment)
            model_glyphs = evaluator.glyphs(assignment)
            harfbuzz_glyphs, _succeeded, _snapshots = shaper.shape(text)
            shown = "".join(prove_addsub.display_text(model, display_map, glyph_id) for glyph_id in harfbuzz_glyphs)
            if model_glyphs != harfbuzz_glyphs:
                glyph_mismatches += 1
                examples.append({"text": text, "kind": "model vs harfbuzz"})
            if shown != oracle.render(text):
                oracle_mismatches += 1
                examples.append({"text": text, "kind": "harfbuzz vs oracle", "shown": shown})
        return glyph_mismatches, oracle_mismatches, examples[:3]
    except Exception as error:
        raise RuntimeError(f"validate_samples failed: {error}") from error


def main(argv=None):
    """Prove (and optionally sample-validate) every chain shape; write the report.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frame", type=int, default=3)
        parser.add_argument("--operands", type=int, default=3)
        parser.add_argument("--integer", type=int, default=2)
        parser.add_argument("--fraction", type=int, default=1)
        parser.add_argument("--validate", type=int, default=0)
        parser.add_argument("--seed", type=int, default=validate_model.DEFAULT_SEED)
        arguments = parser.parse_args(argv)
        started = time.perf_counter()
        cpu_started = prove_addsub.cpu_seconds()
        ttf_path, display_path = build_fonts.ensure_font(arguments.frame)
        model = gsub_model.FontModel(ttf_path, display_path)
        display_map = prove_addsub.load_display(display_path)
        oracle = testlib.Oracle(testlib.OperandWidths(pc.constants.DEFAULT_MAX_DIGITS, arguments.frame))
        shaper = validate_model.Shaper(ttf_path) if arguments.validate else None
        shapes = chain_shapes(oracle, arguments.operands, arguments.integer, arguments.fraction)
        reports = []
        for shape in shapes:
            report, (manager, paths, _specification) = prove_addsub.prove_shape(model, display_map, shape,
                                                                                keep_paths=True)
            report["computes"] = not shape.overflow
            if arguments.validate:
                glyph_mismatches, oracle_mismatches, examples = validate_samples(
                    model, shaper, oracle, display_map, shape, manager, paths, arguments.validate, arguments.seed)
                report.update({"sampled": arguments.validate, "glyph_mismatches": glyph_mismatches,
                               "oracle_mismatches": oracle_mismatches, "examples": examples})
            reports.append(report)
            if report[pc.KEY_VERDICT] != pc.VERDICT_PROVEN or report.get("glyph_mismatches") \
                    or report.get("oracle_mismatches"):
                print(json.dumps(report, ensure_ascii=False), flush=True)
        proven = all(report[pc.KEY_VERDICT] == pc.VERDICT_PROVEN for report in reports)
        summary = {
            pc.KEY_FONT: pc.SMALL_LABEL_TEMPLATE.format(width=arguments.frame), "frame_W": arguments.frame, "max_operands": arguments.operands,
            "integer_digits": arguments.integer, "fraction_digits": arguments.fraction,
            "shape_count": len(reports),
            "computing_shapes": sum(1 for report in reports if report["computes"]),
            "inputs_covered": sum(report[pc.KEY_INPUTS] for report in reports),
            "max_paths": max(report[pc.KEY_PATHS] for report in reports),
            "max_cell_nodes": max(report["max_cell_nodes"] for report in reports),
            "sampled_lines": sum(report.get("sampled", 0) for report in reports),
            "sampled_glyph_mismatches": sum(report.get("glyph_mismatches", 0) for report in reports),
            "sampled_oracle_mismatches": sum(report.get("oracle_mismatches", 0) for report in reports),
            pc.KEY_SECONDS: round(time.perf_counter() - started, 1),
            "cpu_seconds": round(prove_addsub.cpu_seconds() - cpu_started, 1),
            pc.KEY_PEAK_RSS_MB: prove_addsub.peak_rss_mb(),
            pc.KEY_VERDICT: pc.VERDICT_PROVEN if proven else pc.VERDICT_REFUTED,
            pc.KEY_SHAPES: reports,
        }
        output = os.path.join(pc.RESULTS_DIR, f"chains_{pc.SMALL_LABEL_TEMPLATE.format(width=arguments.frame)}_m{arguments.operands}_i{arguments.integer}"
                                              f"_f{arguments.fraction}.json")
        with open(output, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({key: value for key, value in summary.items() if key != pc.KEY_SHAPES}))
        return 0 if proven and not summary["sampled_glyph_mismatches"] and not summary["sampled_oracle_mismatches"] else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
