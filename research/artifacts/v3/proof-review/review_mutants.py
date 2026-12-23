#!/usr/bin/env python3
"""Reviewer's own planted defects: does the author's prover refute each one, exactly?

Usage:
    python3 review_mutants.py --proof-dir ../proof --ttf FONT.ttf --display FONT.display.json \
        --frame 3 --width 3 --out results/review_mutants_W3_n3.json

Every mutant edits the author's loaded FontModel (never the TTF and never the author's code) so
that the compiled GSUB program behaves as if the font had the defect. None of these defects is one
of the author's seven. For each mutant the review records:

- the prover's verdict over every shape of the slice and its exact counterexample count per shape
  (MDD satisfying count of the mismatch guard);
- CONFIRMATION of the prover's witness: the mutated model run CONCRETELY on that line (a separate
  code path from the symbolic run) must show the text the prover reported, and that text must
  differ from ``line + str(int(A) op int(B))`` computed here;
- EXACTNESS on every shape with at most --enumerate-limit inputs: all assignments enumerated, the
  mutated symbolic result decoded and compared with Python arithmetic; the number of wrong lines
  must equal the prover's counterexample count, and every wrong line must satisfy the mutant's
  intended trigger predicate (so the defect is as narrow as designed and was still caught).

Every exception fails the run (exit 2). Exit 1 if any mutant is not refuted, not confirmed, or not
exact.
"""

import argparse
import itertools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import review_common  # noqa: E402
import rerun  # noqa: E402

RADIX = 10
LOOKUP_SINGLE = 1
LOOKUP_CHAIN_CONTEXT = 6
PLUS = "+"


def operands_of(line):
    """Return (left text, operator, right text) of ``A op B =``.

    Args:
        line: the typed line.
    """
    try:
        body = line[:-1]
        for operator_char in rerun.OPERATORS:
            if operator_char in body:
                left_text, right_text = body.split(operator_char)
                return left_text, operator_char, right_text
        raise ValueError(f"no operator in {line!r}")
    except Exception as error:
        raise RuntimeError(f"operands_of({line!r}) failed: {error}") from error


def column_digit(text, column):
    """Return the digit of ``text`` in ``column`` (0 = units), or 0 above its length.

    Args:
        text: digit string.
        column: column index.
    """
    try:
        return int(text[-1 - column]) if column < len(text) else 0
    except Exception as error:
        raise RuntimeError(f"column_digit failed: {error}") from error


def trigger_pair_7_8(line):
    """Return True if the line is A + B with some column holding a_k = 7 and b_k = 8.

    Args:
        line: the typed line.
    """
    try:
        left_text, operator_char, right_text = operands_of(line)
        if operator_char != PLUS:
            return False
        return any(column < len(left_text) and column < len(right_text)
                   and column_digit(left_text, column) == 7 and column_digit(right_text, column) == 8
                   for column in range(max(len(left_text), len(right_text))))
    except Exception as error:
        raise RuntimeError(f"trigger_pair_7_8 failed: {error}") from error


def trigger_units_carry_into_tens(line):
    """Return True if A + B carries out of the units column and the tens column is an operand column.

    Args:
        line: the typed line.
    """
    try:
        left_text, operator_char, right_text = operands_of(line)
        return (operator_char == PLUS and max(len(left_text), len(right_text)) >= 2
                and column_digit(left_text, 0) + column_digit(right_text, 0) >= RADIX)
    except Exception as error:
        raise RuntimeError(f"trigger_units_carry_into_tens failed: {error}") from error


def trigger_equal(line):
    """Return True if int(A) == int(B).

    Args:
        line: the typed line.
    """
    try:
        left_text, _operator_char, right_text = operands_of(line)
        return int(left_text) == int(right_text)
    except Exception as error:
        raise RuntimeError(f"trigger_equal failed: {error}") from error


def trigger_minus_seven(line):
    """Return True if the exact result is -7.

    Args:
        line: the typed line.
    """
    try:
        left_text, operator_char, right_text = operands_of(line)
        return operator_char != PLUS and int(left_text) - int(right_text) == -7
    except Exception as error:
        raise RuntimeError(f"trigger_minus_seven failed: {error}") from error


def trigger_negative(line):
    """Return True if the exact result is negative (loose predicate for the ZEROS mutant).

    Args:
        line: the typed line.
    """
    try:
        left_text, operator_char, right_text = operands_of(line)
        return operator_char != PLUS and int(left_text) < int(right_text)
    except Exception as error:
        raise RuntimeError(f"trigger_negative failed: {error}") from error


def trigger_any(line):
    """Return True (no narrowness claim).

    Args:
        line: the typed line.
    """
    try:
        return bool(line)
    except Exception as error:
        raise RuntimeError(f"trigger_any failed: {error}") from error


class MutantKit:
    """Edits on a loaded FontModel (glyph lookups by internal name)."""

    def __init__(self, gsub_model, model):
        """Bind the author's module and one model.

        Args:
            gsub_model: author's gsub_model module.
            model: FontModel to edit.
        """
        try:
            self.gsub_model = gsub_model
            self.model = model
            self.lookup_of = {name: index for index, name in model.pipeline_names().items()}
        except Exception as error:
            raise RuntimeError(f"MutantKit init failed: {error}") from error

    def glyph(self, name):
        """Return the glyph id of an internal glyph name.

        Args:
            name: internal name.
        """
        try:
            return self.model.internal_ids[name]
        except Exception as error:
            raise RuntimeError(f"glyph({name}) failed: {error}") from error

    def subtables(self, pipeline_name):
        """Return the (mutable) subtable list of one pipeline lookup.

        Args:
            pipeline_name: e.g. 'RIPPLE'.
        """
        try:
            return self.model.lookups[self.lookup_of[pipeline_name]].subtables
        except Exception as error:
            raise RuntimeError(f"subtables({pipeline_name}) failed: {error}") from error

    def retarget_entry(self, pipeline_name, subtable_index, source_name, expected_name, new_name):
        """Change ONE coverage entry of one Type 8 subtable (fails if the entry is not as expected).

        Args:
            pipeline_name: lookup.
            subtable_index: subtable index.
            source_name: covered glyph.
            expected_name: its current substitute.
            new_name: planted substitute.
        """
        try:
            subtable = self.subtables(pipeline_name)[subtable_index]
            coverage_index = subtable.coverage[self.glyph(source_name)]
            if subtable.substitutes[coverage_index] != self.glyph(expected_name):
                raise ValueError(f"{pipeline_name}[{subtable_index}] {source_name} is not -> {expected_name}")
            subtable.substitutes[coverage_index] = self.glyph(new_name)
            return 1
        except Exception as error:
            raise RuntimeError(f"retarget_entry failed: {error}") from error

    def fetch_pair_entry(self, pipeline_name, operand_glyph, source_name, expected_name, new_name):
        """Change ONE entry of the FETCH subtable whose farthest backtrack is ``operand_glyph``.

        Args:
            pipeline_name: e.g. 'FETCH_2'.
            operand_glyph: operand digit glyph the subtable reads, e.g. 'cd2P_7'.
            source_name: rod glyph before the read.
            expected_name: rod glyph after a correct read.
            new_name: planted rod glyph.
        """
        try:
            for index, subtable in enumerate(self.subtables(pipeline_name)):
                if subtable.backtrack and self.glyph(operand_glyph) in subtable.backtrack[-1].members:
                    if self.glyph(source_name) in subtable.coverage:
                        return self.retarget_entry(pipeline_name, index, source_name, expected_name, new_name)
            raise ValueError(f"no {pipeline_name} subtable reads {operand_glyph}")
        except Exception as error:
            raise RuntimeError(f"fetch_pair_entry failed: {error}") from error

    def drop_carry_into_tens(self):
        """NORMALIZE: a rod whose right neighbour carries +1 and is the units column ignores the carry.

        A new first subtable covers what the carry-free subtable 6 covers, with its substitutes, under
        the lookahead [carry +1 glyphs, the glyphs the units pointer becomes]: only the tens rod has
        the units column and then the pointer to its right.
        """
        try:
            subtables = self.subtables("NORMALIZE")
            carry_free = subtables[6]
            carry_plus_one = subtables[3]
            if carry_free.lookahead or len(carry_plus_one.lookahead) != 1:
                raise ValueError("NORMALIZE layout is not the one this mutant was written for")
            pointer_names = ["bq"] + [name for name in self.model.internal_names if name.startswith("ptc")]
            pointer = self.gsub_model.Matcher(frozenset(self.glyph(name) for name in pointer_names))
            planted = self.gsub_model.Subtable(carry_free.kind)
            planted.coverage = dict(carry_free.coverage)
            planted.backtrack = []
            planted.lookahead = [carry_plus_one.lookahead[0], pointer]
            planted.substitutes = list(carry_free.substitutes)
            subtables.insert(0, planted)
            return 1
        except Exception as error:
            raise RuntimeError(f"drop_carry_into_tens failed: {error}") from error

    def shorten_zeros_lookahead(self):
        """ZEROS subtable 3: drop the farthest lookahead element (length 2 -> 1)."""
        try:
            subtable = self.subtables("ZEROS")[3]
            rule = next(iter(subtable.rules_by_glyph.values()))[0]
            if len(rule.lookahead) != 2:
                raise ValueError("ZEROS[3] lookahead is not of length 2")
            rule.lookahead = rule.lookahead[:1]
            return 1
        except Exception as error:
            raise RuntimeError(f"shorten_zeros_lookahead failed: {error}") from error

    def new_single_lookup(self, source_name, target_name):
        """Append a Type 1 lookup mapping one glyph to another; return its index.

        Args:
            source_name: glyph.
            target_name: substitute.
        """
        try:
            subtable = self.gsub_model.Subtable(LOOKUP_SINGLE)
            subtable.mapping = {self.glyph(source_name): self.glyph(target_name)}
            index = len(self.model.lookups)
            self.model.lookups.append(self.gsub_model.Lookup(index, LOOKUP_SINGLE, 0, None, [subtable]))
            return index
        except Exception as error:
            raise RuntimeError(f"new_single_lookup failed: {error}") from error

    def seal_rule_first(self, input_name, backtrack_names, wrong_target):
        """SEAL: before the real rules, plant (keep-correct rule, wrong rule) for one input glyph.

        Rule 1: input after ``backtrack_names`` and followed by a hidden digit -> SEAL's own
        'not last digit' nested lookup (correct behaviour). Rule 2: input after ``backtrack_names``
        and last -> a planted lookup writing ``wrong_target``.

        Args:
            input_name: glyph at the input position (e.g. 'h7').
            backtrack_names: glyph names the nearest non-skipped output glyph may be.
            wrong_target: planted substitute.
        """
        try:
            subtables = self.subtables("SEAL")
            not_last = next(iter(subtables[1].rules_by_glyph.values()))[0]
            backtrack = [self.gsub_model.Matcher(frozenset(self.glyph(name) for name in backtrack_names))]
            wrong_index = self.new_single_lookup(input_name, wrong_target)
            input_id = self.glyph(input_name)
            planted = self.gsub_model.Subtable(LOOKUP_CHAIN_CONTEXT)
            planted.format_number = 3
            planted.coverage = frozenset([input_id])
            keep = self.gsub_model.ContextRule(backtrack, [], list(not_last.lookahead), list(not_last.records),
                                               self.model.next_rule_id())
            wrong = self.gsub_model.ContextRule(backtrack, [], [], [(0, wrong_index)], self.model.next_rule_id())
            planted.rules_by_glyph = {input_id: (keep, wrong)}
            subtables.insert(0, planted)
            return 2
        except Exception as error:
            raise RuntimeError(f"seal_rule_first failed: {error}") from error


def mutants():
    """Return [(name, edit(kit) -> edits, trigger predicate, predicate description)]."""
    try:
        return [
            ("control (no defect)", None, None, "none"),
            ("M1 RIPPLE: positive column value 5 with a borrow in writes 3, not 4 (one (value, borrow) pair)",
             lambda kit: kit.retarget_entry("RIPPLE", 0, "sgp5P", "rs4_0", "rs3_0"), trigger_any,
             "no narrowness claim (pair is internal to RIPPLE)"),
            ("M1b FETCH_2: digit pair a_k = 7, b_k = 8 of + gives rod 14, not 15 (one digit pair)",
             lambda kit: kit.fetch_pair_entry("FETCH_2", "cd2P_7", "rvp8_L", "rvp15_L", "rvp14_L"),
             trigger_pair_7_8, "+ with some column a_k = 7 and b_k = 8"),
            ("M2 NORMALIZE: the carry out of the units column is dropped, only into the tens column",
             lambda kit: kit.drop_carry_into_tens(), trigger_units_carry_into_tens,
             "+ with a_0 + b_0 >= 10 and an operand of >= 2 digits"),
            ("M3 ZEROS: lookahead of the negative leading-zero rule one element too short",
             lambda kit: kit.shorten_zeros_lookahead(), trigger_negative, "result negative"),
            ("M4 SEAL: a result of exactly 0 (A = B) shows 1",
             lambda kit: kit.seal_rule_first("h0", ["eqDone"], "res1"), trigger_equal, "int(A) == int(B)"),
            ("M5 SEAL: a result of exactly -7 shows -8",
             lambda kit: kit.seal_rule_first("h7", ["hsMinus"], "res8"), trigger_minus_seven, "A - B == -7"),
        ]
    except Exception as error:
        raise RuntimeError(f"mutants failed: {error}") from error


def decode(prove_addsub, model, display_map, glyph_ids):
    """Return the displayed text of glyph ids.

    Args:
        prove_addsub: author's module (display_text).
        model: FontModel.
        display_map: display map.
        glyph_ids: glyph ids.
    """
    try:
        return "".join(prove_addsub.display_text(model, display_map, glyph_id) for glyph_id in glyph_ids)
    except Exception as error:
        raise RuntimeError(f"decode failed: {error}") from error


def run_mutant(modules, arguments, display_map, shapes, mutant):
    """Prove every shape under one mutant; confirm and enumerate; return its report.

    Args:
        modules: (gsub_model, mdd, spec, prove_addsub).
        arguments: parsed arguments.
        display_map: display map.
        shapes: shapes.
        mutant: entry of mutants().
    """
    try:
        gsub_model, _mdd, _spec, prove_addsub = modules
        name, edit, predicate, predicate_text = mutant
        started = time.perf_counter()
        model = review_common.reachable_model_class(gsub_model)(arguments.ttf)
        edits = edit(MutantKit(gsub_model, model)) if edit else 0
        refuted, prover_count, enumerated_count, exact_shapes, outside_predicate = [], 0, 0, 0, []
        witness = None
        for shape in shapes:
            report, (manager, paths, _specification) = prove_addsub.prove_shape(model, display_map, shape,
                                                                               keep_paths=True)
            count = report["counterexamples"]
            prover_count += count
            if report["verdict"] != rerun.VERDICT_PROVEN:
                refuted.append(shape.label())
                if witness is None and "counterexample_text" in report:
                    witness = report
            if RADIX ** shape.variable_count <= arguments.enumerate_limit:
                wrong = 0
                for assignment in itertools.product(range(RADIX), repeat=shape.variable_count):
                    text = shape.text_of(assignment)
                    shown = decode(prove_addsub, model, display_map,
                                   model.evaluate_paths(manager, paths, list(assignment)))
                    if shown != rerun.expected_display(text, arguments.frame):
                        wrong += 1
                        if predicate is not None and not predicate(text) and len(outside_predicate) < 5:
                            outside_predicate.append({"line": text, "shown": shown})
                enumerated_count += wrong
                if wrong != count:
                    raise ValueError(f"{name} {shape.label()}: prover counts {count}, enumeration {wrong}")
                exact_shapes += 1
        result = {"mutant": name, "edits": edits, "shapes": len(shapes), "refuted_shapes": len(refuted),
                  "refuted_labels": refuted, "prover_counterexamples": prover_count,
                  "enumerated_shapes": exact_shapes, "enumerated_wrong_lines": enumerated_count,
                  "trigger_predicate": predicate_text, "wrong_lines_outside_predicate": outside_predicate,
                  "seconds": round(time.perf_counter() - started, 2)}
        if witness is not None:
            text = witness["counterexample_text"]
            concrete = decode(prove_addsub, model, display_map, model.shape_concrete(text))
            expected = rerun.expected_display(text, arguments.frame)
            result.update({"counterexample": text, "prover_says_shown": witness["counterexample_model"],
                           "concrete_mutant_shows": concrete, "python_expects": expected,
                           "spec_expects": witness["counterexample_expected"],
                           "confirmed": concrete == witness["counterexample_model"] != expected
                           and witness["counterexample_expected"] == expected})
        is_control = edit is None
        result["as_expected"] = (not refuted if is_control else
                                 bool(refuted) and result.get("confirmed", False) and not outside_predicate)
        return result
    except Exception as error:
        raise RuntimeError(f"run_mutant({mutant[0]}) failed: {error}") from error


def main(argv=None):
    """Run every mutant and write the report.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--proof-dir", default=review_common.DEFAULT_PROOF_DIR)
        parser.add_argument("--ttf", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--frame", type=int, required=True)
        parser.add_argument("--width", type=int, required=True)
        parser.add_argument("--enumerate-limit", type=int, default=10_000)
        parser.add_argument("--out", required=True)
        arguments = parser.parse_args(argv)
        modules = review_common.load_proof_package(arguments.proof_dir)
        display_map = modules[3].load_display(arguments.display)
        shapes = modules[2].slice_shapes(arguments.width, arguments.frame)
        results = []
        for mutant in mutants():
            result = run_mutant(modules, arguments, display_map, shapes, mutant)
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
        summary = {"ttf": os.path.abspath(arguments.ttf), "frame": arguments.frame, "width": arguments.width,
                   "all_as_expected": all(result["as_expected"] for result in results), "mutants": results}
        os.makedirs(os.path.dirname(os.path.abspath(arguments.out)), exist_ok=True)
        with open(arguments.out, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({"all_as_expected": summary["all_as_expected"]}))
        return 0 if summary["all_as_expected"] else 1
    except Exception as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
