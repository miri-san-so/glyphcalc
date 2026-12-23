#!/usr/bin/env python3
"""Prove (by symbolic simulation over MDDs) that a GlyphCalc font adds and subtracts exactly.

Usage:
    python3 research/artifacts/v3/proof/prove_addsub.py --frame 3 --width 3
    python3 research/artifacts/v3/proof/prove_addsub.py --shipped --width 4

For every shape (len A, len B, op) of the slice (spec.py), the line ``A op B =`` is run through
the model of HarfBuzz GSUB (gsub_model.py) with every digit a free variable. The result is, per
output position, a set of (glyph, MDD guard) pairs. The decoded text (display map of the build)
is then compared with the specification for ALL assignments at once:

1. the paths are partitioned by the display length of every position (classes);
2. in each class the decoded length must equal len(line) + len(expected result) for every
   assignment of the class, and every character must equal the expected one.

Both checks are MDD identities (an unsatisfiable mismatch guard), so a PROVEN shape is proven for
all 10^(len A + len B) inputs of that shape, under the model. A failed check prints a concrete
counterexample.
"""

import argparse
import hashlib
import json
import os
import resource
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import proof_constants as pc  # noqa: E402
import gsub_model  # noqa: E402
import mdd  # noqa: E402
import spec  # noqa: E402
import build_fonts  # noqa: E402

FALSE = mdd.FALSE
TRUE = mdd.TRUE
BYTES_PER_MB = 1024 * 1024


def file_md5(file_path):
    """Return the hex md5 of a file (which font a report is about).

    Args:
        file_path: path.
    """
    try:
        with open(file_path, "rb") as handle:
            return hashlib.md5(handle.read()).hexdigest()
    except Exception as error:
        raise RuntimeError(f"file_md5({file_path}) failed: {error}") from error


def peak_rss_mb():
    """Return the peak resident set size of this process in MB (macOS reports bytes)."""
    try:
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        divisor = BYTES_PER_MB if sys.platform == "darwin" else 1024
        return round(peak / divisor, 1)
    except Exception as error:
        raise RuntimeError(f"peak_rss_mb failed: {error}") from error


def cpu_seconds():
    """Return the user + system CPU time of this process so far (load-independent cost)."""
    try:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return usage.ru_utime + usage.ru_stime
    except Exception as error:
        raise RuntimeError(f"cpu_seconds failed: {error}") from error


def load_display(display_path):
    """Return the display map (internal glyph name -> text) of a build.

    The `=?` glyphs of a build with the mark (v3 item 2.8, D57; the display map's qmark_glyphs) show '=' plus
    constants.QMARK_SENTINEL, so a '=' still drawn as `=?` next to its result never matches the spec: every
    proven line has a result, and its '=' must be the plain eqShown that REVEAL_EQ writes.

    Args:
        display_path: path of the .display.json file.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            payload = json.load(display_file)
        display_map = dict(payload["display"])
        for name in payload.get(pc.constants.DISPLAY_KEY_QMARK_GLYPHS) or ():
            display_map[name] = display_map[name] + pc.constants.QMARK_SENTINEL
        return display_map
    except Exception as error:
        raise RuntimeError(f"load_display({display_path}) failed: {error}") from error


def display_has_qmark(display_path):
    """Return True if a build draws `=?` (v3 item 2.8, D57: its display map lists qmark_glyphs).

    Args:
        display_path: path of the .display.json file.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            return bool(json.load(display_file).get(pc.constants.DISPLAY_KEY_QMARK_GLYPHS))
    except Exception as error:
        raise RuntimeError(f"display_has_qmark({display_path}) failed: {error}") from error


def display_text(model, display_map, glyph_id):
    """Return the text a glyph shows (an unknown glyph shows <name>, which never matches the spec).

    Args:
        model: FontModel.
        display_map: internal name -> text.
        glyph_id: glyph id.
    """
    try:
        name = model.internal_names[glyph_id]
        if name in pc.constants.SPACE_STATE_GLYPHS or name == pc.constants.GLYPH_SPACE:
            # The shared space glyph shows the space-like character typed (testlib.decode_glyphs);
            # the only one a proven line contains is U+0020.
            return pc.constants.CHAR_SPACE
        if name in (pc.constants.NOTDEF, pc.constants.GLYPH_COMBINING_MARK):
            return f"<{name}>"
        return display_map.get(name, f"<{name}>")
    except Exception as error:
        raise RuntimeError(f"display_text failed: {error}") from error


def length_classes(manager, path, texts):
    """Partition a path by the display length of every cell; return [(guard, lengths)].

    Args:
        manager: MddManager.
        path: Path.
        texts: dict glyph id -> display text.
    """
    try:
        classes = [(path.guard, ())]
        for cell in path.cells:
            by_length = {}
            for glyph_id, guard in cell.items():
                length = len(texts[glyph_id])
                by_length[length] = manager.disjunction(by_length.get(length, FALSE), guard)
            if len(by_length) == 1:
                only_length = next(iter(by_length))
                classes = [(guard, lengths + (only_length,)) for guard, lengths in classes]
                continue
            refined = []
            for class_guard, lengths in classes:
                for length, length_guard in by_length.items():
                    joint = manager.conjunction(class_guard, length_guard)
                    if joint != FALSE:
                        refined.append((joint, lengths + (length,)))
            classes = refined
        return classes
    except Exception as error:
        raise RuntimeError(f"length_classes failed: {error}") from error


def prefix_char_guard(manager, item, character):
    """Return the guard under which a typed line item shows ``character``.

    Args:
        manager: MddManager.
        item: a character, or a digit-variable level.
        character: one character.
    """
    try:
        if isinstance(item, int):
            if character in pc.DIGIT_CHARS:
                return manager.variable_equals(item, int(character))
            return FALSE
        return TRUE if item == character else FALSE
    except Exception as error:
        raise RuntimeError(f"prefix_char_guard failed: {error}") from error


def check_class(manager, specification, items, path, class_guard, lengths, texts):
    """Return the mismatch guard of one length class (FALSE when the class is proven).

    Args:
        manager: MddManager.
        specification: Specification.
        items: the symbolic line.
        path: Path.
        class_guard: MDD guard of the class.
        lengths: display length of every cell in this class.
        texts: dict glyph id -> display text.
    """
    try:
        total = sum(lengths)
        prefix_length = len(items)
        result_length = total - prefix_length
        length_ok = specification.result_length.get(result_length, FALSE) if result_length >= 0 else FALSE
        mismatch = manager.difference(class_guard, length_ok)
        if mismatch == class_guard:
            return mismatch
        live = manager.conjunction(class_guard, length_ok)
        char_index = 0
        for cell, length in zip(path.cells, lengths):
            for offset in range(length):
                actual = {}
                for glyph_id, guard in cell.items():
                    text = texts[glyph_id]
                    if len(text) != length:
                        continue
                    joint = manager.conjunction(guard, live)
                    if joint != FALSE:
                        actual[text[offset]] = manager.disjunction(actual.get(text[offset], FALSE), joint)
                for character, actual_guard in actual.items():
                    if char_index < prefix_length:
                        expected = prefix_char_guard(manager, items[char_index], character)
                    else:
                        expected = specification.expected_char_guard(result_length, char_index - prefix_length,
                                                                     character)
                    mismatch = manager.disjunction(mismatch, manager.difference(actual_guard, expected))
                char_index += 1
        return mismatch
    except Exception as error:
        raise RuntimeError(f"check_class failed: {error}") from error


def broken_cell_partitions(manager, paths):
    """Return how many cells' guards fail to partition their path guard (pairwise disjoint, union covers it).

    The final comparison reads every assignment of a path through every cell's guards. An assignment
    missing from some cell would fall out of every length class and never be compared, so the proof
    would be vacuous for it. The construction keeps the invariant; this checks it instead of trusting it.

    Args:
        manager: MddManager.
        paths: final paths of one shape.
    """
    try:
        broken = 0
        for path in paths:
            for cell in path.cells:
                union = FALSE
                disjoint = True
                for guard in cell.values():
                    if manager.conjunction(union, guard) != FALSE:
                        disjoint = False
                        break
                    union = manager.disjunction(union, guard)
                if not disjoint or manager.conjunction(union, path.guard) != path.guard:
                    broken += 1
        return broken
    except Exception as error:
        raise RuntimeError(f"broken_cell_partitions failed: {error}") from error


def prove_shape(model, display_map, shape, keep_paths=False):
    """Prove one shape; return a report dict (and the manager and paths when keep_paths).

    Args:
        model: FontModel.
        display_map: internal name -> text.
        shape: spec.Shape.
        keep_paths: also return (manager, paths, specification) for model validation.
    """
    try:
        started = time.perf_counter()
        manager = mdd.MddManager(shape.variable_count)
        specification = shape.specification(manager)
        items = shape.items()
        paths = model.shape_symbolic(manager, items)
        simulated = time.perf_counter()
        texts = {}
        for path in paths:
            for cell in path.cells:
                for glyph_id in cell:
                    if glyph_id not in texts:
                        texts[glyph_id] = display_text(model, display_map, glyph_id)
        mismatch = FALSE
        class_count = 0
        for path in paths:
            for class_guard, lengths in length_classes(manager, path, texts):
                class_count += 1
                mismatch = manager.disjunction(mismatch, check_class(manager, specification, items, path,
                                                                     class_guard, lengths, texts))
        coverage = manager.disjunction_all(path.guard for path in paths)
        broken_cells = broken_cell_partitions(manager, paths)
        roots = [path.guard for path in paths] + [guard for path in paths for cell in path.cells
                                                  for guard in cell.values()]
        report = {
            "shape": shape.label(),
            "variables": shape.variable_count,
            pc.KEY_INPUTS: pc.RADIX ** shape.variable_count,
            pc.KEY_PATHS: len(paths),
            "length_classes": class_count,
            "buffer_glyphs": sorted({len(path.cells) for path in paths}),
            "mdd_nodes_result": manager.reachable_size(roots),
            "mdd_nodes_spec": manager.reachable_size(specification.roots()),
            "max_cell_nodes": max(manager.reachable_size(cell.values()) for path in paths for cell in path.cells),
            pc.KEY_MDD_NODES: manager.node_count(),
            "paths_cover_all_inputs": coverage == TRUE,
            pc.KEY_BROKEN_CELLS: broken_cells,
            "seconds_simulation": round(simulated - started, 3),
            pc.KEY_SECONDS: round(time.perf_counter() - started, 3),
            "counterexamples": manager.satisfying_count(mismatch),
        }
        proven = mismatch == FALSE and coverage == TRUE and broken_cells == 0
        report[pc.KEY_VERDICT] = pc.VERDICT_PROVEN if proven else pc.VERDICT_REFUTED
        if mismatch != FALSE:
            witness = manager.one_assignment(mismatch)
            report["counterexample_text"] = shape.text_of(witness)
            report["counterexample_model"] = "".join(texts[glyph_id] for glyph_id in
                                                     model.evaluate_paths(manager, paths, witness))
            report["counterexample_expected"] = shape.text_of(witness) + specification.evaluate_result(witness)
        if keep_paths:
            return report, (manager, paths, specification)
        return report
    except Exception as error:
        raise RuntimeError(f"prove_shape({shape.label()}) failed: {error}") from error


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
        parser.add_argument("--frame", type=int, help="build/use a font with W = FRAME integer digits")
        parser.add_argument("--shipped", action="store_true", help="use the shipped glyphcalc/fonts font (W = 160)")
        parser.add_argument("--tier1", type=int, default=None, help="with --frame: build the v3.0 tiered engine with this W1 < W (default: v2 single frame)")
        parser.add_argument("--width", type=int, required=True, help="largest operand length to prove")
        parser.add_argument("--no-overflow", action="store_true", help="skip the W+1 overflow shapes")
        parser.add_argument("--operators", default="".join(pc.OPERATOR_CHARS), help="operators to prove")
        parser.add_argument("--diagonal", action="store_true",
                            help="only the largest shapes |A| = |B| = width (per-shape scaling runs)")
        parser.add_argument("--output", help="report path (default results/prove_<font>_n<width>.json)")
        parser.add_argument("--ttf", help="prove this TTF instead (needs --display, --label and --frame)")
        parser.add_argument("--display", help="display map (*.display.json) of --ttf")
        parser.add_argument("--label", help="font label of --ttf in the report and the file name")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Prove every shape of the slice; write a JSON report; exit 1 on any refuted shape.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        if arguments.ttf:
            if not (arguments.display and arguments.label and arguments.frame):
                raise ValueError("--ttf needs --display, --label and --frame")
            ttf_path, display_path, font_label, frame = (os.path.abspath(arguments.ttf),
                                                         os.path.abspath(arguments.display), arguments.label,
                                                         arguments.frame)
        elif arguments.shipped:
            ttf_path, display_path, font_label, frame = (pc.SHIPPED_TTF_PATH, pc.SHIPPED_DISPLAY_PATH, pc.SHIPPED_LABEL,
                                                         pc.constants.DEFAULT_ADDSUB_DIGITS)
        else:
            frame = arguments.frame
            ttf_path, display_path = build_fonts.ensure_font(frame, tier1=arguments.tier1)
            font_label = build_fonts.font_label(frame, arguments.tier1)
        overflow_width = None if (arguments.no_overflow or arguments.shipped) else frame
        started = time.perf_counter()
        cpu_started = cpu_seconds()
        model = gsub_model.FontModel(ttf_path, display_path)
        display_map = load_display(display_path)
        load_seconds = time.perf_counter() - started
        shapes = spec.slice_shapes(arguments.width, overflow_width, tuple(arguments.operators),
                                   display_has_qmark(display_path))
        if arguments.diagonal:
            shapes = [shape for shape in shapes if shape.left_length == shape.right_length == arguments.width]
        reports = []
        for shape in shapes:
            report = prove_shape(model, display_map, shape)
            reports.append(report)
            print(json.dumps({key: report[key] for key in ("shape", pc.KEY_VERDICT, pc.KEY_PATHS, "length_classes",
                                                           "mdd_nodes_result", pc.KEY_SECONDS)}), flush=True)
            if report[pc.KEY_VERDICT] != pc.VERDICT_PROVEN:
                print(json.dumps(report, ensure_ascii=False), flush=True)
        proven = all(report[pc.KEY_VERDICT] == pc.VERDICT_PROVEN for report in reports)
        summary = {
            pc.KEY_FONT: font_label,
            "ttf": os.path.relpath(ttf_path, pc.REPO_DIR),
            "ttf_md5": file_md5(ttf_path),
            "frame_W": frame,
            pc.KEY_WIDTH: arguments.width,
            "overflow_shapes": overflow_width is not None and not arguments.diagonal,
            "diagonal_only": arguments.diagonal,
            "operators": arguments.operators,
            "shape_count": len(reports),
            "inputs_covered": sum(report[pc.KEY_INPUTS] for report in reports),
            "seconds_load": round(load_seconds, 2),
            pc.KEY_SECONDS: round(time.perf_counter() - started, 2),
            "cpu_seconds": round(cpu_seconds() - cpu_started, 2),
            pc.KEY_PEAK_RSS_MB: peak_rss_mb(),
            "max_cell_nodes": max(report["max_cell_nodes"] for report in reports),
            "max_paths": max(report[pc.KEY_PATHS] for report in reports),
            pc.KEY_BROKEN_CELLS: sum(report[pc.KEY_BROKEN_CELLS] for report in reports),
            "max_mdd_nodes_result": max(report["mdd_nodes_result"] for report in reports),
            "max_mdd_nodes_total": max(report[pc.KEY_MDD_NODES] for report in reports),
            "max_shape_seconds": max(report[pc.KEY_SECONDS] for report in reports),
            pc.KEY_VERDICT: pc.VERDICT_PROVEN if proven else pc.VERDICT_REFUTED,
            pc.KEY_SHAPES: reports,
        }
        suffix = "_diagonal" if arguments.diagonal else ""
        output = arguments.output or os.path.join(pc.RESULTS_DIR, f"prove_{font_label}_n{arguments.width}{suffix}.json")
        os.makedirs(os.path.dirname(output), exist_ok=True)
        with open(output, "w", encoding="utf-8") as report_file:
            json.dump(summary, report_file, indent=1, ensure_ascii=False)
        print(json.dumps({key: value for key, value in summary.items() if key != pc.KEY_SHAPES}))
        return 0 if proven else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
