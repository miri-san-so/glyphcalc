#!/usr/bin/env python3
"""Per-pass contracts (form (a) of docs/versions/v3.md §2.4), proven symbolically for every input.

Usage:
    python3 research/artifacts/v3/proof/contracts.py --frame 3 --width 3

For every integer shape ``A op B =`` (no overflow), the symbolic buffer is captured after three
passes and the docstring contract of each pass (glyphcalc/src/gsub_program.py, decision D53) is
checked as an MDD identity, column by column (column k = 10^k, rod at '=' + 2 + W - k):

    LAYOUT     after PAD: one path, a buffer length that depends on the shape only.
    FETCH      after FETCH_4: the rod of column k < max(|A|, |B|) holds rv{a_k + s b_k}, where s is
               +1 for '+' and -1 for '-' / U+2212 (a digit past an operand's length counts 0);
               every rod of a column no operand reached is still unreal (slotC / nrX).
    NORMALIZE  after NORMALIZE: the rod of column k < max(|A|, |B|) holds ne{d}_{c} with
               (d, c) = truncated_division(x_k + c_{k-1}), c_{-1} = 0 (the point rod of an integer
               line passes no carry). By telescoping, sum d_k 10^k + c_top 10^L = A op B.
    RIPPLE     after RIPPLE: the rod of column k < max(|A|, |B|) holds the k-th digit of |A op B|,
               as rs{m}_{b} (result >= 0) or rn{m}_{b} / rnz (result < 0).

With --plant K, font mutant K of mutation_check.py is planted first: the violated contract shows
which pass is wrong (localisation). Writes results/contracts_W<W>_n<width>[_mutantK].json.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import build_fonts  # noqa: E402
import glyph_inventory as inventory  # noqa: E402  (glyphcalc/src)
import gsub_model  # noqa: E402
import mdd  # noqa: E402
import mutation_check  # noqa: E402
import spec  # noqa: E402

FALSE = mdd.FALSE
TRUE = mdd.TRUE
CONTRACT_LAYOUT = "LAYOUT"
CONTRACT_FETCH = "FETCH"
CONTRACT_NORMALIZE = "NORMALIZE"
CONTRACT_RIPPLE = "RIPPLE"
RESULT_POSITIVE = "rs"
RESULT_NEGATIVE = "rn"
LAST_FETCH = pc.constants.LOOKUP_FETCH_PASSES[-1]
CAPTURED_PASSES = {pc.constants.LOOKUP_PAD: CONTRACT_LAYOUT, LAST_FETCH: CONTRACT_FETCH,
                   pc.constants.LOOKUP_NORMALIZE: CONTRACT_NORMALIZE, pc.constants.LOOKUP_RIPPLE: CONTRACT_RIPPLE}


def glyph_tables(model):
    """Return name-decoding tables: {glyph id: value} for rods, normalized rods and ripple digits.

    Args:
        model: FontModel.
    """
    try:
        limit = inventory.accumulator_limit()
        real = {}
        for value in range(-limit, limit + 1):
            for flag in inventory.ROD_FLAGS:
                real[model.internal_ids[inventory.real_rod(value, flag)]] = value
        normalized = {}
        for digit in inventory.signed_range():
            for carry in range(-inventory.carry_limit(), inventory.carry_limit() + 1):
                name = inventory.normalized_rod(digit, carry)
                if name in model.internal_ids:
                    normalized[model.internal_ids[name]] = (digit, carry)
        rippled = {model.internal_ids[inventory.GLYPH_NEGATIVE_ZERO]: (RESULT_NEGATIVE, 0)}
        for prefix in (RESULT_POSITIVE, RESULT_NEGATIVE):
            for value in range(pc.RADIX):
                for borrow in range(2):
                    rippled[model.internal_ids[f"{prefix}{value}_{borrow}"]] = (prefix, value)
        unreal = {model.internal_ids[inventory.GLYPH_VALUE_SLOT], model.internal_ids[inventory.GLYPH_NEVER_EXHAUSTED]}
        return real, normalized, rippled, unreal
    except Exception as error:
        raise RuntimeError(f"glyph_tables failed: {error}") from error


def capture(model, manager, shape):
    """Run a shape and return {contract: copied paths} at the captured passes.

    Args:
        model: FontModel.
        manager: MddManager.
        shape: spec.Shape.
    """
    try:
        names = model.pipeline_names()
        captured = {}

        def observer(lookup_index, paths):
            """Copy the paths after a captured pass.

            Args:
                lookup_index: lookup just applied.
                paths: list of Path.
            """
            try:
                contract = CAPTURED_PASSES.get(names[lookup_index])
                if contract:
                    captured[contract] = [gsub_model.Path(path.guard, [dict(cell) for cell in path.cells])
                                          for path in paths]
            except Exception as error:
                raise RuntimeError(f"observer failed: {error}") from error

        model.shape_symbolic(manager, shape.items(), observer)
        return captured
    except Exception as error:
        raise RuntimeError(f"capture failed: {error}") from error


def rod_position(model, path, frame, column):
    """Return the buffer index of the rod of ``column`` (10^column) in a path.

    Args:
        model: FontModel.
        path: Path.
        frame: W.
        column: k.
    """
    try:
        equal_id = model.internal_ids[inventory.GLYPH_EQ_CHAIN]
        equal_positions = [index for index, cell in enumerate(path.cells) if set(cell) == {equal_id}]
        if len(equal_positions) != 1:
            raise ValueError(f"{len(equal_positions)} unconditional '=' cells")
        return equal_positions[0] + 2 + frame - column
    except Exception as error:
        raise RuntimeError(f"rod_position failed: {error}") from error


def mismatch_of_cell(manager, cell, expected_table):
    """Return the guard under which a cell breaks its contract.

    Args:
        manager: MddManager.
        cell: dict glyph id -> guard.
        expected_table: dict glyph id -> guard under which that glyph is correct there (absent: never).
    """
    try:
        mismatch = FALSE
        for glyph_id, guard in cell.items():
            mismatch = manager.disjunction(mismatch, manager.difference(guard, expected_table.get(glyph_id, FALSE)))
        return mismatch
    except Exception as error:
        raise RuntimeError(f"mismatch_of_cell failed: {error}") from error


def table_from_values(decoded, partition):
    """Return {glyph id: guard}: a glyph decoding to value v is correct exactly when partition says v.

    Args:
        decoded: dict glyph id -> decoded value.
        partition: dict value -> guard.
    """
    try:
        return {glyph_id: partition[value] for glyph_id, value in decoded.items() if value in partition}
    except Exception as error:
        raise RuntimeError(f"table_from_values failed: {error}") from error


def ripple_table(manager, rippled, digit_partition, negative):
    """Return {glyph id: guard} of the RIPPLE contract for one column.

    Args:
        manager: MddManager.
        rippled: dict glyph id -> (sign prefix, magnitude digit).
        digit_partition: partition of the expected magnitude digit.
        negative: guard of a negative result.
    """
    try:
        positive = manager.negation(negative)
        table = {}
        for glyph_id, (prefix, value) in rippled.items():
            sign_guard = negative if prefix == RESULT_NEGATIVE else positive
            guard = manager.conjunction(sign_guard, digit_partition.get(value, FALSE))
            if guard != FALSE:
                table[glyph_id] = guard
        return table
    except Exception as error:
        raise RuntimeError(f"ripple_table failed: {error}") from error


def check_shape(model, tables, frame, shape):
    """Check the four contracts on one shape; return {contract: number of violating inputs}.

    Args:
        model: FontModel.
        tables: glyph_tables(model).
        frame: W.
        shape: spec.Shape (integer, no overflow).
    """
    try:
        real, normalized, rippled, unreal = tables
        manager = mdd.MddManager(shape.variable_count)
        specification = spec.Specification(manager, shape)
        captured = capture(model, manager, shape)
        columns = max(shape.left_length, shape.right_length)
        sign = 1 if shape.operator_char == pc.constants.CHAR_PLUS else -1
        left = spec.operand_partitions(manager, shape.left_levels, columns)
        right = spec.operand_partitions(manager, shape.right_levels, columns)
        column_sums = [mdd.partition_combine(manager, mdd.summed, left[column],
                                             mdd.signed_partition(manager, right[column], sign))
                       for column in range(columns)]
        unreal_table = {glyph_id: TRUE for glyph_id in unreal}
        violations = {}
        layout_paths = captured[CONTRACT_LAYOUT]
        violations[CONTRACT_LAYOUT] = 0 if len(layout_paths) == 1 and layout_paths[0].guard == TRUE else 1
        for contract in (CONTRACT_FETCH, CONTRACT_NORMALIZE, CONTRACT_RIPPLE):
            mismatch = FALSE
            for path in captured[contract]:
                carry_in = mdd.partition_constant(0)
                for column in range(frame):
                    cell = path.cells[rod_position(model, path, frame, column)]
                    if contract == CONTRACT_FETCH:
                        expected = table_from_values(real, column_sums[column]) if column < columns else unreal_table
                    elif column >= columns:
                        continue
                    elif contract == CONTRACT_NORMALIZE:
                        totals = mdd.partition_combine(manager, mdd.summed, column_sums[column], carry_in)
                        pairs = {}
                        for total, guard in totals.items():
                            pair = inventory.truncated_division(total)
                            pairs[pair] = manager.disjunction(pairs.get(pair, FALSE), guard)
                        expected = table_from_values(normalized, pairs)
                        carry_in = {}
                        for (_digit, carry), guard in pairs.items():
                            carry_in[carry] = manager.disjunction(carry_in.get(carry, FALSE), guard)
                    else:
                        expected = ripple_table(manager, rippled, specification.magnitude[column],
                                                specification.negative)
                    mismatch = manager.disjunction(mismatch, manager.conjunction(
                        path.guard, mismatch_of_cell(manager, cell, expected)))
            violations[contract] = manager.satisfying_count(mismatch)
        return violations
    except Exception as error:
        raise RuntimeError(f"check_shape({shape.label()}) failed: {error}") from error


def main(argv=None):
    """Check the contracts for every integer shape up to --width; write a report.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frame", type=int, default=3)
        parser.add_argument("--width", type=int, default=3)
        parser.add_argument("--plant", type=int, help="plant font mutant number K of mutation_check.mutants()")
        arguments = parser.parse_args(argv)
        started = time.perf_counter()
        ttf_path, _display_path = build_fonts.ensure_font(arguments.frame)
        model = gsub_model.FontModel(ttf_path, _display_path)
        planted = None
        if arguments.plant is not None:
            planted, kind, _model_class, edit, _ripple = mutation_check.mutants()[arguments.plant]
            if kind != mutation_check.KIND_FONT:
                raise ValueError(f"mutant {arguments.plant} is not a font mutant")
            edit(model)
        tables = glyph_tables(model)
        reports = []
        for shape in spec.slice_shapes(arguments.width):
            violations = check_shape(model, tables, arguments.frame, shape)
            reports.append({"shape": shape.label(), "violations": violations})
            print(json.dumps(reports[-1]), flush=True)
        totals = {contract: sum(report["violations"][contract] for report in reports)
                  for contract in CAPTURED_PASSES.values()}
        summary = {"frame_W": arguments.frame, pc.KEY_WIDTH: arguments.width, "planted_mutant": planted,
                   "shape_count": len(reports),
                   "violations_total": totals,
                   pc.KEY_VERDICT: pc.VERDICT_PROVEN if not any(totals.values()) else pc.VERDICT_REFUTED,
                   pc.KEY_SECONDS: round(time.perf_counter() - started, 2), pc.KEY_SHAPES: reports}
        suffix = "" if arguments.plant is None else f"_mutant{arguments.plant}"
        output = os.path.join(pc.RESULTS_DIR, f"contracts_{pc.SMALL_LABEL_TEMPLATE.format(width=arguments.frame)}_n{arguments.width}{suffix}.json")
        with open(output, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1)
        print(json.dumps({key: value for key, value in summary.items() if key != pc.KEY_SHAPES}))
        return 0 if summary[pc.KEY_VERDICT] == pc.VERDICT_PROVEN else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
