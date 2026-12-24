#!/usr/bin/env python3
"""Mutation check: show that the prover REFUTES wrong fonts, wrong engine models and wrong specs.

Usage:
    python3 research/artifacts/v3/proof/mutation_check.py --frame 3 --width 2

A proof tool that says PROVEN for everything is worthless; this script plants one defect at a time
and requires a REFUTED verdict with a concrete counterexample that is confirmed independently:

    control                      no defect: must be PROVEN
    font: NORMALIZE digit        column sum 7 (no carry) writes digit 6
    font: RIPPLE digit           positive column 5 (no borrow) writes 4
    font: FETCH_2 off by one     every read of operand A (t = 2) looks one glyph too close
    engine: Type 8 lookahead     reverse lookups see the glyphs as they were BEFORE the pass
    engine: no lookup flags      IgnoreLigatures / IgnoreMarks are not honoured
    engine: Type 6 backtrack     forward context backtrack reads the pass's INPUT, not its output
    spec: off by one             the specification of + is A + B + 1
    checker: dropped guard       one final cell loses one glyph's guard, so the assignments under it are
                                 in no length class and are never compared. Only the cell-partition
                                 assertion of prove_shape can catch this: it must REFUTE with 0
                                 counterexamples and a broken partition, not pass vacuously.

A font or engine mutant's counterexample is confirmed by running the mutated model concretely on
that line and decoding it (it must differ from testlib's Oracle). A spec mutant's counterexample is
confirmed by the Oracle agreeing with the unmutated model, not with the mutated specification.
"""

import argparse
import functools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import build_fonts  # noqa: E402
import gsub_model  # noqa: E402
import mdd  # noqa: E402
import prove_addsub  # noqa: E402
import spec  # noqa: E402
import testlib  # noqa: E402

FALSE = mdd.FALSE
KIND_CONTROL = "control"
KIND_FONT = "font"
KIND_ENGINE = "engine"
KIND_SPEC = "spec"
KIND_CHECKER = "checker"


class LookaheadBeforePassModel(gsub_model.FontModel):
    """Engine mutant: Type 8 lookahead reads the buffer as it was before the pass."""

    def reverse_pass(self, manager, path, lookup):
        """Apply a Type 8 lookup whose lookahead (wrongly) sees the pre-pass glyphs.

        Args:
            manager: MddManager.
            path: Path (modified).
            lookup: Lookup of type 8.
        """
        try:
            before = [dict(cell) for cell in path.cells]
            original_match = self.match_sequence

            def match_before(match_manager, cells, start, step, matchers, match_lookup):
                """Match lookahead against the pre-pass copy.

                Args:
                    match_manager: MddManager.
                    cells: cells (ignored for lookahead).
                    start: first position.
                    step: direction.
                    matchers: matchers.
                    match_lookup: lookup.
                """
                try:
                    source = before if step > 0 else cells
                    return original_match(match_manager, source, start, step, matchers, match_lookup)
                except Exception as error:
                    raise RuntimeError(f"match_before failed: {error}") from error

            self.match_sequence = match_before
            try:
                super().reverse_pass(manager, path, lookup)
            finally:
                self.match_sequence = original_match
        except Exception as error:
            raise RuntimeError(f"LookaheadBeforePassModel.reverse_pass failed: {error}") from error


class NoLookupFlagsModel(gsub_model.FontModel):
    """Engine mutant: lookup flags are ignored (no glyph is ever skipped)."""

    def is_skipped(self, glyph_id, lookup):
        """Return False: nothing is skipped.

        Args:
            glyph_id: glyph id.
            lookup: Lookup.
        """
        try:
            return False
        except Exception as error:
            raise RuntimeError(f"NoLookupFlagsModel.is_skipped failed: {error}") from error


class BacktrackInputModel(gsub_model.FontModel):
    """Engine mutant: Type 6 backtrack reads the pass's input buffer instead of its output."""

    def position_outcomes(self, manager, lookup, output_cells, input_cells, position):
        """Delegate with the input cells left of ``position`` standing in for the output buffer.

        Args:
            manager: MddManager.
            lookup: Lookup.
            output_cells: ignored (replaced).
            input_cells: input cells.
            position: index into input_cells.
        """
        try:
            return super().position_outcomes(manager, lookup, input_cells[:position], input_cells, position)
        except Exception as error:
            raise RuntimeError(f"BacktrackInputModel.position_outcomes failed: {error}") from error


class DroppedGuardModel(gsub_model.FontModel):
    """Checker mutant: the first final cell with several glyphs loses one of them (a vacuity hole)."""

    def shape_symbolic(self, manager, items, observer=None):
        """Run the real model, then delete one glyph entry from one cell of every final path.

        Args:
            manager: MddManager.
            items: shape items.
            observer: optional per-lookup callback.
        """
        try:
            paths = super().shape_symbolic(manager, items, observer)
            for path in paths:
                for cell in path.cells:
                    if len(cell) > 1:
                        del cell[max(cell)]
                        break
            return paths
        except Exception as error:
            raise RuntimeError(f"DroppedGuardModel.shape_symbolic failed: {error}") from error


def retarget(model, pipeline_name, old_target, new_target, without_lookahead=True):
    """Font mutant: in one Type 8 lookup, every substitute ``old_target`` becomes ``new_target``.

    Args:
        model: FontModel (modified).
        pipeline_name: e.g. 'NORMALIZE'.
        old_target: internal glyph name of the original substitute.
        new_target: internal glyph name of the planted wrong substitute.
        without_lookahead: only change subtables with no lookahead (the no-carry / no-borrow rule).
    """
    try:
        index = {name: lookup_index for lookup_index, name in model.pipeline_names().items()}[pipeline_name]
        old_id, new_id = model.internal_ids[old_target], model.internal_ids[new_target]
        changed = 0
        for subtable in model.lookups[index].subtables:
            if without_lookahead and subtable.lookahead:
                continue
            for position, target in enumerate(subtable.substitutes):
                if target == old_id:
                    subtable.substitutes[position] = new_id
                    changed += 1
        if not changed:
            raise ValueError(f"{pipeline_name}: no substitute {old_target}")
        return changed
    except Exception as error:
        raise RuntimeError(f"retarget({pipeline_name}) failed: {error}") from error


def shorten_fetch(model, pipeline_name):
    """Font mutant: drop the nearest wildcard of every longest backtrack of one FETCH pass.

    Args:
        model: FontModel (modified).
        pipeline_name: e.g. 'FETCH_2'.
    """
    try:
        index = {name: lookup_index for lookup_index, name in model.pipeline_names().items()}[pipeline_name]
        subtables = model.lookups[index].subtables
        longest = max(len(subtable.backtrack) for subtable in subtables)
        changed = 0
        for subtable in subtables:
            if len(subtable.backtrack) == longest:
                subtable.backtrack = subtable.backtrack[1:]
                changed += 1
        return changed
    except Exception as error:
        raise RuntimeError(f"shorten_fetch failed: {error}") from error


def off_by_one_ripple(manager, first_digits, second_digits, sign):
    """Spec mutant: the + ripple starts with carry 1 (A + B + 1).

    Args:
        manager: MddManager.
        first_digits: partitions, units first.
        second_digits: partitions, units first.
        sign: +1 or -1.
    """
    try:
        carry = mdd.partition_constant(1 if sign > 0 else 0)
        digits = []
        for first, second in zip(first_digits, second_digits):
            total = mdd.partition_combine(manager, mdd.summed, first, mdd.signed_partition(manager, second, sign),
                                          carry)
            digits.append(mdd.partition_combine(manager, mdd.column_digit, total))
            carry = mdd.partition_combine(manager, mdd.column_carry, total)
        return digits, carry
    except Exception as error:
        raise RuntimeError(f"off_by_one_ripple failed: {error}") from error


def mutants():
    """Return [(name, kind, model class, model edit or None, spec ripple or None)]."""
    try:
        return [
            ("control", KIND_CONTROL, gsub_model.FontModel, None, None),
            ("font: NORMALIZE digit 7 -> 6", KIND_FONT, gsub_model.FontModel,
             functools.partial(retarget, pipeline_name=pc.constants.LOOKUP_NORMALIZE, old_target="nep7_0",
                               new_target="nep6_0"), None),
            ("font: RIPPLE digit 5 -> 4", KIND_FONT, gsub_model.FontModel,
             functools.partial(retarget, pipeline_name=pc.constants.LOOKUP_RIPPLE, old_target="rs5_0",
                               new_target="rs4_0"), None),
            ("font: FETCH_2 reads one glyph too close", KIND_FONT, gsub_model.FontModel,
             functools.partial(shorten_fetch, pipeline_name=f"{pc.constants.LOOKUP_FETCH_PREFIX}2"), None),
            ("engine: Type 8 lookahead sees pre-pass glyphs", KIND_ENGINE, LookaheadBeforePassModel, None, None),
            ("engine: lookup flags ignored", KIND_ENGINE, NoLookupFlagsModel, None, None),
            ("engine: Type 6 backtrack reads the input buffer", KIND_ENGINE, BacktrackInputModel, None, None),
            ("spec: + is A + B + 1", KIND_SPEC, gsub_model.FontModel, None, off_by_one_ripple),
            ("checker: one final cell loses one glyph's guard", KIND_CHECKER, DroppedGuardModel, None, None),
        ]
    except Exception as error:
        raise RuntimeError(f"mutants failed: {error}") from error


def decode_glyphs(model, display_map, glyph_ids):
    """Return the displayed text of glyph ids.

    Args:
        model: FontModel.
        display_map: internal name -> text.
        glyph_ids: glyph ids.
    """
    try:
        return "".join(prove_addsub.display_text(model, display_map, glyph_id) for glyph_id in glyph_ids)
    except Exception as error:
        raise RuntimeError(f"decode_glyphs failed: {error}") from error


def run_mutant(mutant, ttf_path, display_map, shapes, oracle, reference_model, display_path=None, qmark=False):
    """Prove every shape under one mutant; return its report.

    Args:
        mutant: entry of mutants().
        ttf_path: font path.
        display_map: internal name -> text.
        shapes: shapes to prove.
        oracle: testlib Oracle.
        reference_model: unmutated FontModel (to confirm spec counterexamples).
        display_path: display map path (the model's lookup list).
        qmark: True for a `=?` build (the oracle marks every '=' without a result, as the display map does).
    """
    try:
        name, kind, model_class, edit, ripple = mutant
        started = time.perf_counter()
        model = model_class(ttf_path, display_path)
        edited = edit(model) if edit else 0
        original_ripple = spec.ripple
        if ripple is not None:
            spec.ripple = ripple
        try:
            refuted_shapes, witness = [], None
            broken_cells, counterexamples = 0, 0
            for shape in shapes:
                try:
                    report = prove_addsub.prove_shape(model, display_map, shape)
                except RuntimeError as error:
                    report = {pc.KEY_VERDICT: pc.VERDICT_REFUTED, "error": str(error)[:300]}
                broken_cells += report.get(pc.KEY_BROKEN_CELLS, 0)
                counterexamples += report.get("counterexamples", 0)
                if report[pc.KEY_VERDICT] != pc.VERDICT_PROVEN:
                    refuted_shapes.append(shape.label())
                    if witness is None and "counterexample_text" in report:
                        witness = report
        finally:
            spec.ripple = original_ripple
        result = {"mutant": name, "kind": kind, "edits": edited, "refuted_shapes": len(refuted_shapes),
                  "shapes": len(shapes), pc.KEY_BROKEN_CELLS: broken_cells, "counterexamples": counterexamples,
                  pc.KEY_SECONDS: round(time.perf_counter() - started, 2)}
        if kind == KIND_CHECKER:
            result["confirmed"] = broken_cells > 0 and counterexamples == 0 and len(refuted_shapes) == len(shapes)
        if witness is not None:
            text = witness["counterexample_text"]
            result["counterexample"] = text
            result["mutant_shows"] = witness["counterexample_model"]
            result["spec_expects"] = witness["counterexample_expected"]
            result["oracle"] = oracle.render(text, mark_qmark=qmark)
            if kind == KIND_SPEC:
                truth = decode_glyphs(reference_model, display_map, reference_model.shape_concrete(text))
                result["confirmed"] = truth == result["oracle"] != result["spec_expects"]
            else:
                shown = decode_glyphs(model, display_map, model.shape_concrete(text))
                result["confirmed"] = shown == result["mutant_shows"] != result["oracle"]
        expected_verdict = pc.VERDICT_PROVEN if kind == KIND_CONTROL else pc.VERDICT_REFUTED
        actual_verdict = pc.VERDICT_PROVEN if not refuted_shapes else pc.VERDICT_REFUTED
        result["verdict"] = actual_verdict
        result["as_expected"] = actual_verdict == expected_verdict and (
            kind == KIND_CONTROL or result.get("confirmed", False))
        return result
    except Exception as error:
        raise RuntimeError(f"run_mutant({mutant[0]}) failed: {error}") from error


def main(argv=None):
    """Run every mutant; write results/mutation_check.json; exit 1 unless all behave as expected.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frame", type=int, default=3)
        parser.add_argument("--width", type=int, default=2)
        parser.add_argument("--tier1", type=int, default=None, help="W1 of a tiered build; default single frame")
        arguments = parser.parse_args(argv)
        ttf_path, display_path = build_fonts.ensure_font(arguments.frame, tier1=arguments.tier1)
        display_map = prove_addsub.load_display(display_path)
        qmark = prove_addsub.display_has_qmark(display_path)
        shapes = spec.slice_shapes(arguments.width, arguments.frame, qmark=qmark)
        oracle = testlib.Oracle(testlib.OperandWidths(pc.constants.DEFAULT_MAX_DIGITS, arguments.frame))
        reference_model = gsub_model.FontModel(ttf_path, display_path)
        results = []
        for mutant in mutants():
            result = run_mutant(mutant, ttf_path, display_map, shapes, oracle, reference_model, display_path, qmark)
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
        summary = {"frame_W": arguments.frame, pc.KEY_WIDTH: arguments.width,
                   "all_as_expected": all(result["as_expected"] for result in results), "mutants": results}
        output = os.path.join(pc.RESULTS_DIR, f"mutation_check_{build_fonts.font_label(arguments.frame, arguments.tier1)}_n{arguments.width}.json")
        with open(output, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({"all_as_expected": summary["all_as_expected"]}))
        return 0 if summary["all_as_expected"] else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
